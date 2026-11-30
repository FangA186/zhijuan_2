"""Durable admission and lifecycle for teacher listening-audio jobs."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from .identity import request_hash

JOB_KIND = "listening_audio"
ACTIVE = {"QUEUED", "RUNNING"}
DEADLINE_MINUTES = 30


class AudioAdmissionError(RuntimeError):
    """The audio request cannot be admitted under the current session state."""


class ListeningAudioRepository:
    def __init__(self, jobs=None):
        from services.api.repositories import PostgresJobRepository
        self.jobs = jobs or PostgresJobRepository()
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg

    def admit(self, session_id, expected_version, *, generation_job_id, options, narration,
              spec_snapshot, read_config, meta, request_key):
        digest = request_hash(session_id=session_id, generation_job_id=generation_job_id,
                              options=options, narration=narration)
        now = datetime.now(timezone.utc)
        job = {"job_id": str(uuid4()), "job_kind": JOB_KIND,
               "exam_id": f"listening-audio:{session_id}",
               "session_id": session_id, "generation_job_id": generation_job_id,
               "request_key": request_key, "request_hash": digest,
               "options": options, "narration": narration,
               "spec_snapshot": spec_snapshot, "read_config": read_config, "meta": meta,
               "status": "QUEUED", "stage": "queued", "version": 1,
               "created_at": now.isoformat(), "updated_at": now.isoformat(),
               "deadline_utc": (now + timedelta(minutes=DEADLINE_MINUTES)).isoformat()}
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE",
                               (session_id,)).fetchone()
            if not row:
                raise AudioAdmissionError("工作会话不存在")
            if row[0] != expected_version:
                from services.workbench.repository import WorkbenchConflict
                raise WorkbenchConflict("工作会话版本已变化，请刷新后重试")
            prior = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'=%s "
                "AND snapshot->>'request_key'=%s FOR UPDATE", (JOB_KIND, request_key)).fetchone()
            if prior:
                if prior[0].get("request_hash") != digest:
                    raise AudioAdmissionError("同一请求编号已用于不同的听力音频设置")
                return prior[0]
            active = conn.execute(
                "SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'=%s AND snapshot->>'session_id'=%s "
                "AND snapshot->>'status'=ANY(%s) LIMIT 1 FOR UPDATE",
                (JOB_KIND, session_id, list(ACTIVE))).fetchone()
            if active:
                raise AudioAdmissionError("听力音频任务仍在执行")
            state = dict(row[1])
            state["listening_audio"] = {"status": "QUEUED", "job_id": job["job_id"],
                                        "job_status": "QUEUED", "generation_job_id": generation_job_id,
                                        "updated_at": now.isoformat()}
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)",
                         (job["exam_id"], json.dumps(job, ensure_ascii=False)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING",
                         (job["job_id"],))
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                         (json.dumps(state, ensure_ascii=False), session_id))
        return job

    def start(self, job):
        current = self.jobs.get_by_job_id(job["job_id"])
        if not current or current["status"] != "QUEUED":
            return None
        now = datetime.now(timezone.utc).isoformat()
        current.update(status="RUNNING", stage="synthesizing", started_at=now, updated_at=now,
                       version=current["version"] + 1)
        return self.jobs.replace(current, current["version"] - 1)

    def finish(self, job, status, *, report=None, file=None, error=None):
        now = datetime.now(timezone.utc).isoformat()
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE",
                               (job["exam_id"],)).fetchone()
            if not row:
                return None
            current = dict(row[0])
            if current.get("status") not in {"QUEUED", "RUNNING"}:
                return None
            current.update(status=status, stage="done" if status == "COMPLETED" else "failed",
                           updated_at=now, version=current.get("version", 1) + 1)
            if report:
                current["report"] = report
            if file:
                current["file_id"] = file["id"]
            if error:
                current["error"] = str(error)[:500]
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                         (json.dumps(current, ensure_ascii=False), job["exam_id"]))
            session_row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE",
                                       (job["session_id"],)).fetchone()
            if session_row:
                state = dict(session_row[1])
                value = {"status": status, "job_id": job["job_id"],
                         "job_status": status, "updated_at": now,
                         "generation_job_id": job.get("generation_job_id")}
                if report:
                    value.update({"duration_seconds": report.get("estimated_seconds"),
                                  "speech_segments": report.get("speech_segments")})
                if file:
                    value.update({"file_id": file["id"], "media_type": file["media_type"], "name": file["name"]})
                if error:
                    value["error"] = str(error)[:300]
                state["listening_audio"] = value
                if file:
                    conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,version,file) "
                                 "VALUES (%s,%s,'generated',%s,%s::jsonb) ON CONFLICT(file_id) DO NOTHING",
                                 (file["id"], job["session_id"], file.get("version", 1),
                                  json.dumps(file, ensure_ascii=False)))
                conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                             (json.dumps(state, ensure_ascii=False), job["session_id"]))
        return status
