"""PostgreSQL persistence for mutable document drafts and private answers."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any

from services.api.repositories import PostgresJobRepository
from services.workbench.template_upload_link import lock_workbench_upload, link_workbench_upload


class DraftConflict(RuntimeError):
    pass


class TemplateDocumentRepository:
    def __init__(self, jobs=None):
        self.jobs = jobs or PostgresJobRepository()
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg

    def create_upload(self, snapshot: dict[str, Any], draft: dict[str, Any], job: dict[str, Any]):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("parse-template:" + job["template_id"],))
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("parse:" + job["request_key"],))
            prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' AND snapshot->>'request_key'=%s LIMIT 1 FOR UPDATE", (job["request_key"],)).fetchone()
            if prior:
                if prior[0].get("request_hash") != job.get("request_hash"):
                    raise ValueError("Idempotency-Key cannot be reused for different upload content")
                return copy.deepcopy(prior[0])
            session = (lock_workbench_upload(conn, job, snapshot=snapshot)
                if job.get('referenced_file_ids') or job.get('pending_file_references') or job.get('source_purpose_digest')
                else lock_workbench_upload(conn, job))
            conn.execute("INSERT INTO exam_templates(template_id,current_version,source_kind,search_job_id) VALUES (%s,1,'upload',NULL)",
                         (snapshot["template_id"],))
            public_snapshot = {key: value for key, value in snapshot.items() if key != "source_bundle"}
            conn.execute("INSERT INTO exam_template_versions(template_id,template_version,structure_version,snapshot) VALUES (%s,1,1,%s::jsonb)",
                         (snapshot["template_id"], json.dumps(public_snapshot)))
            conn.execute("INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES (%s,%s,NULL)",
                         (snapshot["template_id"], job["source_revision"]))
            conn.execute("INSERT INTO exam_template_document_drafts(template_id,draft_version,document) VALUES (%s,1,%s::jsonb)",
                         (snapshot["template_id"], json.dumps(draft)))
            conn.execute("INSERT INTO exam_template_private_answers(template_id,draft_version,answers) VALUES (%s,1,%s::jsonb)",
                         (snapshot["template_id"], json.dumps({"answers": [], "unclassified": []})))
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)",
                         (job["exam_id"], json.dumps(job)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING",
                         (job["job_id"],))
            link_workbench_upload(conn, session, snapshot, job)
        return job

    def get_draft(self, template_id: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT draft_version,document FROM exam_template_document_drafts WHERE template_id=%s", (template_id,)).fetchone()
        return {"draft_version": row[0], "document": copy.deepcopy(row[1])} if row else None

    def save_draft(self, template_id: str, expected: int, document: dict[str, Any], answers: dict[str, Any] | None = None) -> int:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            previous = conn.execute("SELECT answers FROM exam_template_private_answers WHERE template_id=%s AND draft_version=%s", (template_id, expected)).fetchone()
            row = conn.execute("UPDATE exam_template_document_drafts SET document=%s::jsonb,draft_version=draft_version+1,confirmed_template_version=NULL,updated_at=now() "
                "WHERE template_id=%s AND draft_version=%s RETURNING draft_version", (json.dumps(document), template_id, expected)).fetchone()
            if not row:
                raise DraftConflict("草稿版本已变化")
            version = row[0]
            copied = answers if answers is not None else (previous[0] if previous else {"answers": [], "unclassified": []})
            conn.execute("INSERT INTO exam_template_private_answers(template_id,draft_version,answers) VALUES (%s,%s,%s::jsonb)",
                         (template_id, version, json.dumps(copied)))
            removed = conn.execute("DELETE FROM exam_template_current_selection WHERE selection_key='current' AND snapshot->>'template_id'=%s", (template_id,)).rowcount
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id='current' FOR UPDATE").fetchone() if removed else None
            if row and row[0].get("status") in {"QUEUED", "RUNNING", "PAUSED"}:
                job = row[0]
                job.update(status="CANCELLED" if job["status"] == "QUEUED" else "RECONCILING", stop_requested=True,
                           error="模板草稿已变化，旧规划结果失效", version=job["version"] + 1)
                conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id='current'", (json.dumps(job),))
            return version

    def answers(self, template_id: str, draft_version: int) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT answers FROM exam_template_private_answers WHERE template_id=%s AND draft_version=%s",
                               (template_id, draft_version)).fetchone()
        return copy.deepcopy(row[0]) if row else None

    def save_parsed_if_current(self, job_id: str, template_id: str, base_version: int,
                               document: dict[str, Any], answers: dict[str, Any]) -> int | None:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute("SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                               (job_id,)).fetchone()
            if not row or row[1].get("status") not in {"RUNNING", "RECONCILING"} or row[1].get("stop_requested"):
                return None
            source = conn.execute("SELECT source_revision FROM exam_template_document_sources WHERE template_id=%s FOR UPDATE",
                                  (template_id,)).fetchone()
            if not source or source[0] != row[1].get("source_revision"):
                return None
            updated = conn.execute("UPDATE exam_template_document_drafts SET document=%s::jsonb,draft_version=draft_version+1,"
                "confirmed_template_version=NULL,updated_at=now() WHERE template_id=%s AND draft_version=%s RETURNING draft_version",
                (json.dumps(document), template_id, base_version)).fetchone()
            if not updated:
                return None
            conn.execute("INSERT INTO exam_template_private_answers(template_id,draft_version,answers) VALUES (%s,%s,%s::jsonb)",
                         (template_id, updated[0], json.dumps(answers)))
            if conn.execute("DELETE FROM exam_template_current_selection WHERE selection_key='current' AND snapshot->>'template_id'=%s",
                            (template_id,)).rowcount:
                plan = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id='current' FOR UPDATE").fetchone()
                if plan and plan[0].get("status") in {"QUEUED", "RUNNING", "PAUSED"}:
                    current = plan[0]
                    current.update(status="CANCELLED" if current["status"] == "QUEUED" else "RECONCILING",
                        stop_requested=True, error="模板草稿已变化，旧规划结果失效", version=current["version"] + 1)
                    conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id='current'",
                                 (json.dumps(current),))
            job = row[1]
            job["initial_parse_result"] = {"document": copy.deepcopy(document),
                "private": copy.deepcopy(answers), "source_revision": source[0],
                "draft_version": updated[0], "output_draft_version": updated[0],
                "captured_at": datetime.now(timezone.utc).isoformat()}
            job.update(status="COMPLETED", stage="done", result_discarded=False,
                proposal_available=False, output_draft_version=updated[0], error=None,
                version=job["version"] + 1)
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                         (json.dumps(job), row[0]))
            return updated[0]

    def save_parse_proposal(self, job_id, template_id, source_revision, base_version, document, private):
        from .proposals import save_proposal
        return save_proposal(self, job_id, template_id, source_revision, base_version, document, private)

    def adopt_parse_proposal(self, job_id, template_id, expected_version, source_revision):
        from .proposals import adopt_proposal
        return adopt_proposal(self, job_id, template_id, expected_version, source_revision)

    def get_source_revision(self, template_id: str) -> str | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT source_revision FROM exam_template_document_sources WHERE template_id=%s", (template_id,)).fetchone()
        return row[0] if row else None

    def get_source_bundle(self, template_id: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT source_bundle FROM exam_template_document_sources WHERE template_id=%s", (template_id,)).fetchone()
        return copy.deepcopy(row[0]) if row and row[0] else None

    def save_source_bundle(self, template_id: str, source_revision: str, bundle: dict[str, Any]) -> bool:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute("UPDATE exam_template_document_sources SET source_bundle=%s::jsonb,updated_at=now() WHERE template_id=%s AND source_revision=%s AND source_bundle IS NULL RETURNING template_id",
                               (json.dumps(bundle), template_id, source_revision)).fetchone()
            if row:
                return True
            current = conn.execute("SELECT source_bundle FROM exam_template_document_sources WHERE template_id=%s AND source_revision=%s", (template_id, source_revision)).fetchone()
            return bool(current and current[0])

    def update_source_bundle(self, template_id: str, bundle: dict[str, Any]) -> bool:
        """Append-only supplementary groups: never changes source_revision or the reference bundle."""
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            row = conn.execute("SELECT 1 FROM exam_template_document_sources WHERE template_id=%s FOR UPDATE",
                               (template_id,)).fetchone()
            if not row:
                return False
            conn.execute("UPDATE exam_template_document_sources SET source_bundle=%s::jsonb,updated_at=now() WHERE template_id=%s",
                         (json.dumps(bundle, ensure_ascii=False), template_id))
            return True

    def create_reparse_draft(self, template_id: str, document: dict[str, Any], bundle: dict[str, Any] | None, job: dict[str, Any]):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("parse-template:" + template_id,))
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("parse:" + job["request_key"],))
            prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' AND snapshot->>'request_key'=%s LIMIT 1 FOR UPDATE", (job["request_key"],)).fetchone()
            if prior:
                if prior[0].get("request_hash") != job.get("request_hash"):
                    raise ValueError("Idempotency-Key cannot be reused for another parse")
                return copy.deepcopy(prior[0])
            row = conn.execute("SELECT 1 FROM exam_templates WHERE template_id=%s FOR UPDATE", (template_id,)).fetchone()
            if not row:
                return None
            existing_draft = conn.execute("SELECT 1 FROM exam_template_document_drafts WHERE template_id=%s", (template_id,)).fetchone()
            active = conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' AND snapshot->>'template_id'=%s AND snapshot->>'status'=ANY(%s) LIMIT 1 FOR UPDATE",
                                  (template_id, ["QUEUED", "RUNNING", "RECONCILING"])).fetchone()
            if existing_draft or active:
                raise DraftConflict("已有全文编辑草稿或解析任务")
            if bundle is None:
                conn.execute("INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES (%s,%s,NULL) ON CONFLICT(template_id) DO UPDATE SET source_revision=EXCLUDED.source_revision,source_bundle=NULL,updated_at=now()",
                             (template_id, job["source_revision"]))
            else:
                conn.execute("INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES (%s,%s,%s::jsonb) ON CONFLICT(template_id) DO UPDATE SET source_revision=EXCLUDED.source_revision,source_bundle=EXCLUDED.source_bundle,updated_at=now()",
                             (template_id, job["source_revision"], json.dumps(bundle)))
            conn.execute("INSERT INTO exam_template_document_drafts(template_id,draft_version,document) VALUES (%s,1,%s::jsonb)",
                         (template_id, json.dumps(document)))
            conn.execute("INSERT INTO exam_template_private_answers(template_id,draft_version,answers) VALUES (%s,1,%s::jsonb)",
                         (template_id, json.dumps({"answers": [], "unclassified": []})))
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)", (job["exam_id"], json.dumps(job)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING", (job["job_id"],))
        return job

    def get_source_snapshot(self, template_id: str) -> dict[str, Any] | None:
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT v.snapshot FROM exam_templates t JOIN exam_template_versions v "
                "ON t.template_id=v.template_id AND v.template_version=1 WHERE t.template_id=%s", (template_id,)).fetchone()
        return copy.deepcopy(row[0]) if row else None


    def confirm_v2(self, *args, **kwargs):
        from .confirmations import confirm_v2
        return confirm_v2(self, *args, **kwargs)
