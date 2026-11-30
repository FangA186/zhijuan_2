"""Budgeted tool-call state on the shared search tables."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any


class SearchToolCalls:
    def reserve(self, job_id: str, call_id: str, kind: str, provider: str) -> dict[str, int]:
        from .policy import require_search_enabled
        require_search_enabled()
        if kind not in {"search", "read"}:
            raise ValueError("unsupported search tool")
        cap = 4 if kind == "search" else 10
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                               (job_id,)).fetchone()
            if not row:
                raise ValueError("search job not found")
            job = row[0]
            if job.get("status") != "RUNNING" or job.get("stop_requested"):
                raise ValueError("search job stopped")
            deadline = datetime.fromisoformat(job["deadline_utc"].replace("Z", "+00:00"))
            if deadline <= datetime.now(timezone.utc):
                raise TimeoutError("search job deadline expired")
            counts = conn.execute("SELECT searches,reads FROM exam_template_search_counters "
                                  "WHERE job_id=%s FOR UPDATE", (job_id,)).fetchone()
            index = 0 if kind == "search" else 1
            if counts[index] >= cap:
                raise ValueError(f"{kind} budget exhausted")
            updated = [counts[0], counts[1]]
            updated[index] += 1
            conn.execute("UPDATE exam_template_search_counters SET searches=%s,reads=%s,updated_at=now() "
                         "WHERE job_id=%s", (*updated, job_id))
            conn.execute("INSERT INTO exam_template_search_tool_calls(job_id,call_id,tool_kind,provider,status) "
                         "VALUES (%s,%s,%s,%s,'STARTED')", (job_id, call_id, kind, provider))
            return {"searches": updated[0], "reads": updated[1]}

    def finish_call(self, job_id: str, call_id: str, status: str, *, request_id: str | None = None,
                    usage: dict[str, Any] | None = None, safe_result: dict[str, Any] | None = None) -> None:
        with self.psycopg.connect(self.dsn) as conn:
            conn.execute("UPDATE exam_template_search_tool_calls SET status=%s,provider_request_id=%s,usage=%s::jsonb,"
                         "safe_result=%s::jsonb,finished_at=now() WHERE job_id=%s AND call_id=%s AND status='STARTED'",
                         (status, request_id, json.dumps(usage or {}), json.dumps(safe_result or {}), job_id, call_id))

    def request_stop(self, job_id: str, reason: str) -> None:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute("SELECT exam_id,snapshot FROM generation_jobs "
                               "WHERE snapshot->>'job_id'=%s FOR UPDATE", (job_id,)).fetchone()
            if not row or row[1].get("job_kind") != "template_search" or row[1].get("status") != "RUNNING":
                return
            job = row[1]
            job.update(stop_requested=True, stop_reason=reason[:80], version=job["version"] + 1,
                       updated_at=datetime.now(timezone.utc).isoformat())
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                         (json.dumps(job), row[0]))

    def tool_dispatch_allowed(self, job_id: str, call_id: str) -> bool:
        from .policy import SEARCH_ENABLED
        if not SEARCH_ENABLED:
            return False
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT j.snapshot,c.status FROM generation_jobs j "
                "JOIN exam_template_search_tool_calls c ON c.job_id=j.snapshot->>'job_id' "
                "WHERE c.job_id=%s AND c.call_id=%s", (job_id, call_id)).fetchone()
        if not row or row[1] != "STARTED":
            return False
        job = row[0]
        if job.get("status") != "RUNNING" or job.get("stop_requested"):
            return False
        deadline = datetime.fromisoformat(job["deadline_utc"].replace("Z", "+00:00"))
        return deadline > datetime.now(timezone.utc)

    def counts(self, job_id: str) -> dict[str, int]:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT searches,reads FROM exam_template_search_counters WHERE job_id=%s",
                               (job_id,)).fetchone()
        return {"searches": int(row[0]), "reads": int(row[1])} if row else {"searches": 0, "reads": 0}

    def calls(self, job_id: str) -> list[dict[str, Any]]:
        with self.psycopg.connect(self.dsn) as conn:
            rows = conn.execute("SELECT tool_kind,provider,status,provider_request_id,usage,safe_result,started_at,finished_at "
                                "FROM exam_template_search_tool_calls WHERE job_id=%s ORDER BY started_at",
                                (job_id,)).fetchall()
        keys = ("kind", "provider", "status", "provider_request_id", "usage", "result", "started_at", "finished_at")
        return [dict(zip(keys, row)) for row in rows]

    def url_was_discovered(self, job_id: str, url: str) -> bool:
        for call in self.calls(job_id):
            result = call["result"]
            if call["status"] == "SUCCEEDED" and isinstance(result, dict):
                if url in result.get("source_urls", []) or url in result.get("allowed_links", []):
                    return True
        return False
