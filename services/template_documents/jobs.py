"""Admission and state for template parse jobs on the generation outbox."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from services.api.repositories import PostgresJobRepository

ACTIVE = {"QUEUED", "RUNNING", "RECONCILING"}
MAX_PARSER_CALLS = 32
PARSER_CALL_TIMEOUT_SECONDS = 360
SOURCE_PREPARATION_TIMEOUT_SECONDS = 300
JOB_CLOSEOUT_TIMEOUT_SECONDS = 60


def deadline_for_calls(created_at: str, calls: int) -> str:
    created = datetime.fromisoformat(created_at)
    budget = SOURCE_PREPARATION_TIMEOUT_SECONDS + calls * PARSER_CALL_TIMEOUT_SECONDS + JOB_CLOSEOUT_TIMEOUT_SECONDS
    return (created + timedelta(seconds=budget)).isoformat()


class ParseJobRepository:
    def __init__(self, jobs=None):
        self.jobs = jobs or PostgresJobRepository()
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg

    @staticmethod
    def new_job(template_id, request_key, request_hash, base_version, *, source_revision, reparse=False,
                output_mode="document", workbench_session_id=None, workbench_target_version=None):
        now = datetime.now(timezone.utc)
        job_id = str(uuid4())
        return {"job_id": job_id, "job_kind": "template_parse", "exam_id": f"template-parse:{job_id}",
               "template_id": template_id, "request_key": request_key, "request_hash": request_hash,
               "source_revision": source_revision, "base_draft_version": base_version, "status": "QUEUED", "stage": "queued", "version": 1,
               "reparse": reparse, "output_mode": output_mode,
               "workbench_session_id": workbench_session_id,
               "workbench_target_version": workbench_target_version,
               "workbench_session_version": (workbench_target_version + 1 if workbench_target_version is not None else None),
               "created_at": now.isoformat(), "updated_at": now.isoformat(),
               "deadline_utc": deadline_for_calls(now.isoformat(), MAX_PARSER_CALLS),
               "max_calls": MAX_PARSER_CALLS, "planned_calls": None, "activity": [], "usage": {},
               "usage_status": "unknown", "run_ids": [], "stop_requested": False}

    def find_request_key(self, request_key):
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' AND snapshot->>'request_key'=%s LIMIT 1", (request_key,)).fetchone()
        return copy.deepcopy(row[0]) if row else None

    def admit(self, template_id, request_key, request_hash, base_version, *, source_revision, reparse=False):
        job = self.new_job(template_id, request_key, request_hash, base_version, source_revision=source_revision, reparse=reparse)
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("parse-template:" + template_id,))
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("parse:" + request_key,))
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' AND snapshot->>'request_key'=%s LIMIT 1 FOR UPDATE", (request_key,)).fetchone()
            if row:
                if row[0].get("request_hash") != request_hash:
                    raise ValueError("Idempotency-Key cannot be reused for a different parse request")
                return copy.deepcopy(row[0])
            active = conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' AND snapshot->>'template_id'=%s AND snapshot->>'status'=ANY(%s) LIMIT 1 FOR UPDATE",
                                  (template_id, list(ACTIVE))).fetchone()
            if active:
                raise ValueError("template already has an active parse job")
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)",
                         (job["exam_id"], json.dumps(job)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING", (job["job_id"],))
        return job

    def active_for_template(self, template_id):
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' AND snapshot->>'template_id'=%s AND snapshot->>'status'=ANY(%s) LIMIT 1",
                (template_id, list(ACTIVE))).fetchone()
        return bool(row)

    def latest_for_template(self, template_id):
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' "
                "AND snapshot->>'template_id'=%s ORDER BY (snapshot->>'created_at')::timestamptz DESC LIMIT 1",
                (template_id,)).fetchone()
        return copy.deepcopy(row[0]) if row else None

    def reconciling_for_poll(self, limit=1):
        with self.psycopg.connect(self.dsn) as conn:
            rows = conn.execute("SELECT snapshot FROM generation_jobs WHERE "
                "snapshot->>'job_kind'='template_parse' AND snapshot->>'status'='RECONCILING' "
                "AND COALESCE(snapshot->>'reconcile_auto_poll','true')='true' "
                "AND (snapshot->>'next_reconcile_at' IS NULL OR "
                "(snapshot->>'next_reconcile_at')::timestamptz<=now()) "
                "ORDER BY (snapshot->>'updated_at')::timestamptz LIMIT %s", (limit,)).fetchall()
        return [copy.deepcopy(row[0]) for row in rows]

    def get(self, job_id):
        job = self.jobs.get_by_job_id(job_id)
        return job if job and job.get("job_kind") == "template_parse" else None

    def replace(self, job, expected):
        if job.get("job_kind") != "template_parse":
            raise ValueError("wrong job kind")
        return self.jobs.replace(job, expected)

    def cancel(self, job_id):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute("SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE", (job_id,)).fetchone()
            if not row or row[1].get("job_kind") != "template_parse":
                return None
            job = row[1]
            if job["status"] in {"COMPLETED", "FAILED", "CANCELLED"}:
                return copy.deepcopy(job)
            job["stop_requested"] = True
            job["status"] = "CANCELLED" if job["status"] == "QUEUED" else "RECONCILING"
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            job["version"] += 1
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s", (json.dumps(job), row[0]))
            return copy.deepcopy(job)
