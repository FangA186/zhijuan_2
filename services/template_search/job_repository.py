"""Template-search state on the shared generation job and outbox tables."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any

from services.api.repositories import PostgresJobRepository
from .job_tool_calls import SearchToolCalls


class SearchLeaseBusy(ValueError):
    pass


class TemplateSearchJobRepository(SearchToolCalls):
    def __init__(self, dsn: str | None = None, jobs: PostgresJobRepository | None = None):
        self.jobs = jobs or PostgresJobRepository(dsn)
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg

    def admit(self, job: dict[str, Any]) -> dict[str, Any]:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('template-search-active', 0))")
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (job["request_key"],))
            prior = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='template_search' "
                "AND snapshot->>'request_key'=%s LIMIT 1 FOR UPDATE", (job["request_key"],),
            ).fetchone()
            if prior:
                return copy.deepcopy(prior[0])
            active = conn.execute(
                "SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='template_search' "
                "AND snapshot->>'status'=ANY(%s) LIMIT 1 FOR UPDATE",
                (["QUEUED", "RUNNING", "RECONCILING"],),
            ).fetchone()
            if active:
                raise SearchLeaseBusy("已有检索调用尚未结束或待对账")
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)",
                         (job["exam_id"], json.dumps(job)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                         (job["job_id"], f"dispatch:{job['version']}"))
            conn.execute("INSERT INTO exam_template_search_counters(job_id) VALUES (%s)", (job["job_id"],))
            return copy.deepcopy(job)

    def get(self, job_id: str) -> dict[str, Any] | None:
        job = self.jobs.get_by_job_id(job_id)
        return job if job and job.get("job_kind") == "template_search" else None

    def find_by_request_key(self, request_key: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='template_search' "
                "AND snapshot->>'request_key'=%s LIMIT 1", (request_key,),
            ).fetchone()
        return copy.deepcopy(row[0]) if row else None

    def claim(self, job_id: str) -> dict[str, Any] | None:
        """Atomically admit one outbox delivery; duplicate deliveries are inert."""
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute(
                "SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                (job_id,),
            ).fetchone()
            if not row or row[1].get("job_kind") != "template_search" or row[1].get("status") != "QUEUED":
                return None
            job = row[1]
            job.update(status="RUNNING", started_at=datetime.now(timezone.utc).isoformat(),
                       updated_at=datetime.now(timezone.utc).isoformat(), version=job["version"] + 1)
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                         (json.dumps(job), row[0]))
            return copy.deepcopy(job)

    def replace(self, job: dict[str, Any], expected_version: int, *, dispatch: bool = False) -> dict[str, Any]:
        if job.get("job_kind") != "template_search":
            raise ValueError("not a template-search job")
        return self.jobs.replace(job, expected_version, dispatch=dispatch)

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute(
                "SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE", (job_id,),
            ).fetchone()
            if not row or row[1].get("job_kind") != "template_search":
                return None
            job = row[1]
            if job["status"] in {"COMPLETED", "FAILED", "CANCELLED", "RECONCILING"}:
                return copy.deepcopy(job)
            job["stop_requested"] = True
            job["status"] = "CANCELLED" if job["status"] == "QUEUED" else "RECONCILING"
            job["error"] = "已请求停止；正在核对已发出的 Hermes/搜索调用"
            job["version"] += 1
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                         (json.dumps(job), row[0]))
            return copy.deepcopy(job)

    def seal(self, job_id: str, reason: str) -> dict[str, Any] | None:
        """Stop admitting tools before the worker checks whether existing calls drained."""
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute(
                "SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE", (job_id,),
            ).fetchone()
            if not row or row[1].get("job_kind") != "template_search":
                return None
            job = row[1]
            if job["status"] == "RUNNING":
                job["status"] = "RECONCILING"
                job["seal_reason"] = reason[:80]
                job["version"] += 1
                job["updated_at"] = datetime.now(timezone.utc).isoformat()
                conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                             (json.dumps(job), row[0]))
            return copy.deepcopy(job)
