"""Template versions plus search jobs on the shared PostgreSQL outbox."""
from __future__ import annotations

import copy
import json
from typing import Any

from services.api.repositories import PostgresJobRepository
from .job_repository import TemplateSearchJobRepository


class CandidateLimitExceeded(ValueError):
    pass


class TemplateRepository:
    def __init__(self, dsn: str | None = None, jobs: PostgresJobRepository | None = None):
        self.jobs = jobs or PostgresJobRepository(dsn)
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg
        self.search_jobs = TemplateSearchJobRepository(jobs=self.jobs)

    def save_version(self, template_id: str, snapshot: dict[str, Any], *, invalidate_current=False) -> None:
        version = int(snapshot["template_version"])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (template_id,))
            if (version == 1 and snapshot["source_kind"] == "search" and snapshot.get("complete")
                    and snapshot.get("candidate_eligible")):
                search_job_id = snapshot["search_job_id"]
                conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (search_job_id,))
                count = conn.execute(
                    "SELECT count(*) FROM exam_templates WHERE search_job_id=%s AND source_kind='search'",
                    (search_job_id,),
                ).fetchone()[0]
                if count >= 3:
                    raise CandidateLimitExceeded("每轮最多保存三份完整候选")
            conn.execute(
                "INSERT INTO exam_templates(template_id,current_version,source_kind,search_job_id) "
                "VALUES (%s,%s,%s,%s) ON CONFLICT(template_id) DO UPDATE SET "
                "current_version=EXCLUDED.current_version",
                (template_id, version, snapshot["source_kind"], snapshot.get("search_job_id")),
            )
            conn.execute(
                "INSERT INTO exam_template_versions(template_id,template_version,structure_version,snapshot) "
                "VALUES (%s,%s,%s,%s::jsonb)",
                (template_id, version, snapshot["structure_version"], json.dumps(snapshot)),
            )
            if invalidate_current:
                conn.execute("DELETE FROM exam_template_current_selection WHERE selection_key='current' "
                    "AND snapshot->>'template_id'=%s", (template_id,))

    def get_template(self, template_id: str, version: int | None = None) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            if version is None:
                row = conn.execute(
                    "SELECT v.snapshot FROM exam_templates t JOIN exam_template_versions v "
                    "ON v.template_id=t.template_id AND v.template_version=t.current_version "
                    "WHERE t.template_id=%s", (template_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT snapshot FROM exam_template_versions WHERE template_id=%s AND template_version=%s",
                    (template_id, version),
                ).fetchone()
            return copy.deepcopy(row[0]) if row else None

    def create_confirmation(self, record: dict[str, Any], *, exam_id: str = "current") -> None:
        selection = {key: record[key] for key in ("template_id", "template_version", "structure_version",
            "confirmation_id", "target_region", "source_region", "curriculum", "purpose",
            "corrections_version", "confirmed_at", "acknowledge_region_difference",
            "source_completeness_acknowledged")}
        if exam_id != "current": selection["exam_id"] = exam_id
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute(
                "INSERT INTO exam_template_confirmations(confirmation_id,template_id,template_version,"
                "structure_version,target_region,source_region,curriculum,purpose,corrections_version,corrections,"
                "acknowledge_region_difference,source_completeness_acknowledged) "
                "VALUES (%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,%s::jsonb,%s,%s)",
                (record["confirmation_id"], record["template_id"], record["template_version"],
                 record["structure_version"], json.dumps(record["target_region"]),
                 json.dumps(record.get("source_region")), json.dumps(record["curriculum"]),
                 record["purpose"], record["corrections_version"], json.dumps(record["corrections"]),
                 record["acknowledge_region_difference"], record["source_completeness_acknowledged"]),
            )
            if exam_id == "current":
                conn.execute(
                    "INSERT INTO exam_template_current_selection(selection_key,confirmation_id,snapshot) "
                    "VALUES ('current',%s,%s::jsonb) ON CONFLICT(selection_key) DO UPDATE SET "
                    "confirmation_id=EXCLUDED.confirmation_id,snapshot=EXCLUDED.snapshot,updated_at=now()",
                    (record["confirmation_id"], json.dumps(selection)),
                )
            else:
                row = conn.execute("SELECT version,state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE",
                    (exam_id,)).fetchone()
                state = dict(row[1]) if row else {}
                state["template_selection"] = selection
                if row:
                    conn.execute("UPDATE generation_exam_state SET version=%s,state=%s::jsonb WHERE exam_id=%s",
                        (row[0] + 1, json.dumps(state), exam_id))
                else:
                    conn.execute("INSERT INTO generation_exam_state(exam_id,version,state) VALUES (%s,1,%s::jsonb)",
                        (exam_id, json.dumps(state)))

    def get_confirmation(self, confirmation_id: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute(
                "SELECT confirmation_id,template_id,template_version,structure_version,target_region,"
                "source_region,curriculum,purpose,corrections_version,corrections,confirmed_at,"
                "acknowledge_region_difference,source_completeness_acknowledged "
                "FROM exam_template_confirmations WHERE confirmation_id=%s", (confirmation_id,),
            ).fetchone()
        if not row:
            return None
        keys = ("confirmation_id", "template_id", "template_version", "structure_version", "target_region",
                "source_region", "curriculum", "purpose", "corrections_version", "corrections", "confirmed_at",
                "acknowledge_region_difference", "source_completeness_acknowledged")
        return dict(zip(keys, row))

    def get_current_selection(self, exam_id: str = "current") -> dict[str, Any] | None:
        if exam_id != "current":
            from services.api.store import store_for_exam
            return store_for_exam(exam_id).get_template_selection()
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT snapshot FROM exam_template_current_selection WHERE selection_key=%s", (exam_id,)).fetchone()
        return copy.deepcopy(row[0]) if row else None

    def search_candidates(self, job_id: str, limit: int = 3) -> list[dict[str, Any]]:
        with self.psycopg.connect(self.dsn) as conn:
            rows = conn.execute(
                "SELECT v.snapshot FROM exam_templates t JOIN exam_template_versions v "
                "ON v.template_id=t.template_id AND v.template_version=t.current_version "
                "WHERE t.search_job_id=%s AND v.snapshot->>'complete'='true' "
                "AND v.snapshot->>'candidate_eligible'='true' "
                "ORDER BY v.created_at DESC LIMIT %s", (job_id, min(3, limit)),
            ).fetchall()
        return [copy.deepcopy(row[0]) for row in rows]
