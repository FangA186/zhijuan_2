"""Job snapshot reads and admission transactions."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any


class JobRepositoryReadMixin:
    def get(self, exam_id: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id = %s", (exam_id,)).fetchone()
            return copy.deepcopy(row[0]) if row else None


    def get_by_job_id(self, job_id: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id' = %s", (job_id,)
            ).fetchone()
            if not row:
                row = conn.execute("SELECT snapshot FROM generation_job_history WHERE job_id=%s", (job_id,)).fetchone()
            return copy.deepcopy(row[0]) if row else None


    def find_by_plan(self, exam_id: str, spec_revision: int, plan_hash: str) -> dict[str, Any] | None:
        """Return the existing job bound to the same confirmed blueprint, if any.

        Used by the accept path for idempotent replay: a start request for the
        same spec_revision + plan_hash returns the already-created job in any
        state without creating a new job, a new outbox row or any budget probe.
        Read-only: never touches outbox or draft rows.
        """
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE exam_id = %s "
                "AND (snapshot->>'spec_revision')::int = %s "
                "AND (snapshot->'plan_snapshot'->>'plan_hash') = %s",
                (exam_id, spec_revision, plan_hash),
            ).fetchone()
            return copy.deepcopy(row[0]) if row else None


    def create(self, job: dict[str, Any]) -> dict[str, Any]:
        with self.psycopg.connect(self.dsn) as conn:
            with conn.transaction():
                conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (job["exam_id"],))
                revision = conn.execute(
                    "SELECT spec_revision FROM generation_exam_revisions WHERE exam_id = %s",
                    (job["exam_id"],),
                ).fetchone()
                if not revision or revision[0] != job["spec_revision"]:
                    raise RuntimeError("Current specification revision is not registered")
                layout_snapshot = job.get("reference_layout_snapshot")
                if layout_snapshot:
                    session = conn.execute("SELECT exam_id,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE",
                        (job.get("workbench_session_id"),)).fetchone()
                    if not session or session[0] != job["exam_id"]:
                        raise RuntimeError("Reference layout workbench session changed before job creation")
                    if layout_snapshot.get("mode") in {"native","pdf_components"}:
                        from .job_native_admission import assert_native_job_snapshot
                        assert_native_job_snapshot(conn, job, session[1])
                    else:
                        current = session[1].get("reference_layout") or {}
                        from services.reference_layout.fidelity_policy import resolve
                        if not (resolve(layout_snapshot.get('fidelity_policy')) == resolve(current.get('fidelity_policy')) == resolve(current.get('locked_fidelity_policy'))):
                            raise RuntimeError('Reference layout fidelity changed before job creation')
                        keys = ("template_id", "version", "layout_hash", "source_sha256", "bindings_hash", "structure_version")
                        if (current.get("status") != "LOCKED"
                                or any(current.get(key) != layout_snapshot.get(key) for key in keys)
                                or current.get("locked_version") != current.get("version")
                                or current.get("locked_layout_hash") != current.get("layout_hash")
                                or current.get("locked_source_sha256") != current.get("source_sha256")
                                or current.get("locked_bindings_hash") != current.get("bindings_hash")
                                or current.get("structure_version") != (session[1].get("structure") or {}).get("version")):
                            raise RuntimeError("Reference layout changed before job creation")
                draft = conn.execute(
                    "SELECT state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE",
                    (job["exam_id"],),
                ).fetchone()
                plan = draft[0].get("blueprint", {}) if draft else {}
                expected_plan = job.get("plan_snapshot", {})
                if (not plan.get("confirmed") or plan.get("spec_revision") != job["spec_revision"]
                        or plan.get("revision") != job["revision"]
                        or plan.get("plan_hash") != expected_plan.get("plan_hash")):
                    raise RuntimeError("Confirmed blueprint changed before job creation")
                row = conn.execute(
                    "SELECT snapshot FROM generation_jobs WHERE exam_id = %s FOR UPDATE",
                    (job["exam_id"],),
                ).fetchone()
                if row:
                    previous = row[0]
                    if previous["revision"] == job["revision"] and previous["spec_revision"] == job["spec_revision"]:
                        return copy.deepcopy(previous)
                    if previous["status"] not in {"COMPLETED", "PARTIAL_FAILED", "CANCELLED", "FAILED"}:
                        raise ValueError("An active job already exists for another revision")
                    conn.execute("INSERT INTO generation_job_history(job_id,exam_id,snapshot) VALUES (%s,%s,%s::jsonb) ON CONFLICT(job_id) DO NOTHING", (previous["job_id"],job["exam_id"],json.dumps(previous)))
                conn.execute(
                    "INSERT INTO generation_jobs (exam_id, snapshot) VALUES (%s, %s::jsonb) "
                    "ON CONFLICT (exam_id) DO UPDATE SET snapshot = EXCLUDED.snapshot",
                    (job["exam_id"], json.dumps(job)),
                )
                conn.execute(
                    "INSERT INTO generation_job_outbox (job_id, event_type) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (job["job_id"], f"dispatch:{job['version']}"),
                )
                return copy.deepcopy(job)


    def replace(self, job: dict[str, Any], expected_version: int, *, dispatch: bool = False) -> dict[str, Any]:
        from services.workbench.control_fence import assert_replacement
        assert_replacement(job)
        updated = copy.deepcopy(job)
        updated["version"] = expected_version + 1
        updated["updated_at"] = datetime.now(timezone.utc).isoformat()
        with self.psycopg.connect(self.dsn) as conn:
            with conn.transaction():
                row = conn.execute(
                    "UPDATE generation_jobs SET snapshot = %s::jsonb WHERE exam_id = %s "
                    "AND snapshot->>'job_id' = %s AND (snapshot->>'version')::int = %s "
                    "AND (snapshot->>'control_interrupt' IS DISTINCT FROM 'true' OR "
                    "(%s::jsonb->>'control_interrupt'='true' AND %s IN ('RECONCILING','CANCELLED','FAILED'))) "
                    "RETURNING snapshot",
                    (json.dumps(updated), job["exam_id"], job["job_id"], expected_version, json.dumps(updated), updated['status']),
                ).fetchone()
                if not row:
                    raise RuntimeError("Job changed; retry from current snapshot")
                if dispatch:
                    conn.execute(
                        "INSERT INTO generation_job_outbox (job_id, event_type) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (job["job_id"], f"dispatch:{updated['version']}"),
                    )
        return updated
