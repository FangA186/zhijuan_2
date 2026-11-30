"""Private storage and explicit CAS adoption for paid parser results."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .repository import DraftConflict


def save_proposal(repository, job_id, template_id, source_revision, base_version, document, private):
    with repository.psycopg.connect(repository.dsn) as conn, conn.transaction():
        row = conn.execute("SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                           (job_id,)).fetchone()
        if not row or row[1].get("job_kind") != "template_parse":
            raise DraftConflict("解析任务不存在")
        job_exam_id = row[0]
        job = row[1]
        if (job.get("template_id") != template_id or job.get("source_revision") != source_revision
                or job.get("base_draft_version") != base_version or job.get("proposal_available")):
            raise DraftConflict("解析结果上下文已变化")
        job.setdefault("initial_parse_result", {"document": document, "private": private,
            "source_revision": source_revision, "draft_version": base_version,
            "output_draft_version": None, "captured_at": datetime.now(timezone.utc).isoformat()})
        job.update(status="COMPLETED", stage="done", result_discarded=False,
            proposal={"document": document, "private": private}, proposal_available=True,
            output_draft_version=None, error="解析结果已保留，可由教师明确采用",
            version=job["version"] + 1, updated_at=datetime.now(timezone.utc).isoformat())
        conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                     (json.dumps(job), job_exam_id))


def adopt_proposal(repository, job_id, template_id, expected_version, source_revision):
    with repository.psycopg.connect(repository.dsn) as conn, conn.transaction():
        row = conn.execute("SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                           (job_id,)).fetchone()
        if not row or row[1].get("job_kind") != "template_parse":
            return None
        job_exam_id = row[0]
        job = row[1]
        proposal = job.get("proposal")
        if (job.get("template_id") != template_id or not job.get("proposal_available")
                or job.get("source_revision") != source_revision or not proposal):
            raise DraftConflict("此解析结果不可采用")
        current_source = conn.execute("SELECT source_revision FROM exam_template_document_sources WHERE template_id=%s FOR UPDATE",
                                      (template_id,)).fetchone()
        if not current_source or current_source[0] != source_revision:
            raise DraftConflict("原件已变化，此解析结果不可采用")
        row = conn.execute("UPDATE exam_template_document_drafts SET document=%s::jsonb,draft_version=draft_version+1,"
            "confirmed_template_version=NULL,updated_at=now() WHERE template_id=%s AND draft_version=%s RETURNING draft_version",
            (json.dumps(proposal["document"]), template_id, expected_version)).fetchone()
        if not row:
            raise DraftConflict("草稿已变化，请重新加载后再采用解析结果")
        conn.execute("INSERT INTO exam_template_private_answers(template_id,draft_version,answers) VALUES (%s,%s,%s::jsonb)",
                     (template_id, row[0], json.dumps(proposal["private"])))
        if conn.execute("DELETE FROM exam_template_current_selection WHERE selection_key='current' AND snapshot->>'template_id'=%s",
                        (template_id,)).rowcount:
            plan = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id='current' FOR UPDATE").fetchone()
            if plan and plan[0].get("status") in {"QUEUED", "RUNNING", "PAUSED"}:
                current = plan[0]
                current.update(status="CANCELLED" if current["status"] == "QUEUED" else "RECONCILING",
                    stop_requested=True, error="采用新的解析草稿，旧规划结果失效", version=current["version"] + 1)
                conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id='current'",
                             (json.dumps(current),))
        job["proposal_available"] = False
        job["proposal"] = None
        job["proposal_adopted_at"] = datetime.now(timezone.utc).isoformat()
        job["version"] += 1
        job["updated_at"] = datetime.now(timezone.utc).isoformat()
        conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                     (json.dumps(job), job_exam_id))
        return row[0]
