"""Atomic confirmation of an edited template draft."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4
from typing import Any

from .repository import DraftConflict


def confirm_v2(repository, template_id: str, draft_version: int, projection: dict[str, Any], document: dict[str, Any], original: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    confirmation_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    current = repository.get_draft(template_id)
    if not current or current["draft_version"] != draft_version:
        raise DraftConflict("草稿版本已变化")
    template_version = 2
    structure_version = 2
    snapshot = {"template_id": template_id, "template_version": template_version, "structure_version": structure_version,
        "source_kind": "upload", "target_region": original["target_region"],
        "source_region": original.get("source_region"), "curriculum": original["curriculum"],
        "purpose": original["purpose"], "file_refs": original["file_refs"],
        "source_evidence": original["source_evidence"],
        "structure": projection, "document_v2": document, "complete": True,
        "completeness_evidence": {"source_complete": True, "manual_check_required": False,
            "page_count": len(original["source_bundle"].get("pages", [])), "missing_pages": []},
        "review_items": [], "parse_warnings": [], "match": {"matched": [], "mismatched": [], "unknown": []},
        "corrections_version": draft_version,
        "confirmation_id": confirmation_id}
    confirmation = {"confirmation_id": confirmation_id, "template_id": template_id,
        "template_version": template_version, "structure_version": structure_version,
        "target_region": original["target_region"], "source_region": original.get("source_region"),
        "curriculum": original["curriculum"], "purpose": original["purpose"],
        "corrections_version": draft_version, "corrections": {},
        "acknowledge_region_difference": bool(payload.get("acknowledge_region_difference")),
        "source_completeness_acknowledged": bool(payload.get("source_completeness_acknowledged")),
        "confirmed_at": now}
    selection = {key: confirmation[key] for key in ("template_id", "template_version", "structure_version",
        "confirmation_id", "target_region", "source_region", "curriculum", "purpose", "corrections_version",
        "confirmed_at", "acknowledge_region_difference", "source_completeness_acknowledged")}
    with repository.psycopg.connect(repository.dsn) as conn, conn.transaction():
        row = conn.execute("SELECT draft_version FROM exam_template_document_drafts WHERE template_id=%s FOR UPDATE", (template_id,)).fetchone()
        if not row or row[0] != draft_version:
            raise DraftConflict("草稿版本已变化")
        current_version = conn.execute("SELECT current_version FROM exam_templates WHERE template_id=%s FOR UPDATE", (template_id,)).fetchone()[0]
        template_version = current_version + 1
        previous_structure = conn.execute("SELECT structure_version FROM exam_template_versions WHERE template_id=%s AND template_version=%s",
                                          (template_id, current_version)).fetchone()[0]
        structure_version = previous_structure + 1
        snapshot["template_version"] = template_version
        snapshot["structure_version"] = structure_version
        confirmation["template_version"] = template_version
        confirmation["structure_version"] = structure_version
        selection["template_version"] = template_version
        selection["structure_version"] = structure_version
        conn.execute("INSERT INTO exam_template_versions(template_id,template_version,structure_version,snapshot) VALUES (%s,%s,%s,%s::jsonb)",
                     (template_id, template_version, structure_version, json.dumps(snapshot)))
        conn.execute("UPDATE exam_templates SET current_version=%s WHERE template_id=%s", (template_version, template_id))
        conn.execute("UPDATE exam_template_document_drafts SET confirmed_template_version=%s WHERE template_id=%s", (template_version, template_id))
        conn.execute("INSERT INTO exam_template_confirmations(confirmation_id,template_id,template_version,structure_version,target_region,source_region,curriculum,purpose,corrections_version,corrections,acknowledge_region_difference,source_completeness_acknowledged) VALUES (%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,'{}'::jsonb,%s,%s)",
                     (confirmation_id, template_id, template_version, structure_version, json.dumps(original["target_region"]),
                      json.dumps(original.get("source_region")), json.dumps(original["curriculum"]), original["purpose"], draft_version,
                      confirmation["acknowledge_region_difference"], confirmation["source_completeness_acknowledged"]))
        conn.execute("INSERT INTO exam_template_current_selection(selection_key,confirmation_id,snapshot) VALUES ('current',%s,%s::jsonb) ON CONFLICT(selection_key) DO UPDATE SET confirmation_id=EXCLUDED.confirmation_id,snapshot=EXCLUDED.snapshot,updated_at=now()",
                     (confirmation_id, json.dumps(selection)))
        row = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id='current' FOR UPDATE").fetchone()
        if row and row[0].get("status") in {"QUEUED", "RUNNING", "PAUSED", "RECONCILING"}:
            job = row[0]
            job.update(status="CANCELLED" if job["status"] == "QUEUED" else "RECONCILING",
                       stop_requested=True, error="确认模板已变化，旧规划结果失效", version=job["version"] + 1)
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id='current'", (json.dumps(job),))
    return {"confirmation_id": confirmation_id, "template_id": template_id,
            "template_version": template_version, "structure_version": structure_version,
            "structure_projection": projection, "draft_version": draft_version}
