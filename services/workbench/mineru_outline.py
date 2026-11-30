"""Save evidenced headings of a blank template separately from a usable question structure."""

import json
from datetime import datetime, timezone

from services.template_documents.mineru.runner import VERSION


def layout_outline(job, bundle, result):
    if (
        job.get("file_parser") != VERSION
        or bundle.get("file_parser") != VERSION
        or not bundle.get("complete")
        or bundle.get("errors")
        or job.get("repair_attempt")
        or job.get("semantic_rebind")
        or result.status != "FAILED"
        or result.error_code != "HERMES_OUTPUT_INVALID:TemplateStructureV1:ValueError"
    ):
        return None
    value = result.payload
    if (
        not isinstance(value, dict)
        or value.get("template_id") != job["template_id"]
        or value.get("version") != 1
        or value.get("native_binding_proposal") is not None
        or value.get("material_groups") != []
    ):
        return None
    from .structures import validate_structure

    try:
        validate_structure(value)
    except ValueError as exc:
        if str(exc) != "空结构不能作为可用模板":
            return None
    else:
        return None
    # Only publish headings whose whole text matches a primary MinerU text block.
    # Keep uncertain question ownership and all other rejected fields out.
    texts = {
        "".join(s["text"].split())
        for s in bundle["segments"]
        if s.get("kind") == "text" and s.get("mineru_type") and not s.get("context_only")
    }
    headings = [s["title"] for s in value["sections"]]
    if not headings or any(not "".join(h.split()) in texts for h in headings):
        return None
    return {
        "template_id": job["template_id"],
        "source_revision": job["source_revision"],
        "file_parser": VERSION,
        "headings": headings,
    }


def save_layout_outline(jobs, job, outline, *, recovering=False):
    from .upload_repository import WorkbenchUploadRepositoryMixin

    sid, jid = job["workbench_session_id"], job["job_id"]
    note = "MinerU 已读取参考卷栏目，题型和题量待老师指定。请在考试设置中选择“仅参考版式”。"
    now = datetime.now(timezone.utc).isoformat()
    with jobs.psycopg.connect(jobs.dsn) as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + sid,))
        version, state, exam = conn.execute(
            "SELECT version,snapshot,exam_id FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (sid,)
        ).fetchone()
        (current,) = conn.execute(
            "SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE", (job["exam_id"],)
        ).fetchone()
        (revision,) = conn.execute(
            "SELECT source_revision FROM exam_template_document_sources WHERE template_id=%s FOR SHARE",
            (job["template_id"],),
        ).fetchone()
        expected = job["workbench_session_version"] + int(recovering)
        if (
            current["job_id"] != jid
            or current["version"] != job["version"]
            or current.get("superseded_by")
            or current.get("stop_requested")
            or current["status"] != ("FAILED" if recovering else "RUNNING")
            or version != expected
            or state.get("task", {}).get("id") != jid
            or revision != outline["source_revision"]
        ):
            raise ValueError("参考卷或会话已变化，未保存旧版式栏目")
        state["mineru_outline"] = outline
        state.pop("structure", None)
        state.pop("native_template", None)
        from .structure_evidence import invalidate_structure_evidence

        state["workflow"] = invalidate_structure_evidence(state.get("workflow"))
        for key in ("confirmed_template", "authorization", "plan_id", "generation_job_id"):
            state["workflow"].pop(key, None)
        if state.get("reference_layout"):
            state["reference_layout"] = {**state["reference_layout"], "status": "STALE"}
        state["workflow"].update(stage="specification", summary=note)
        state["structure_binding_stage"] = {"status": "UNSUPPORTED", "template_id": job["template_id"]}
        if exam != "current":
            conn.execute(
                "UPDATE generation_exam_state SET state=jsonb_set(jsonb_set(state,'{template_selection}',"
                "'null'::jsonb),'{blueprint}',coalesce(nullif(state->'blueprint','null'::jsonb),'{}'::jsonb)"
                " || '{\"confirmed\":false}'::jsonb),version=version+1 WHERE exam_id=%s",
                (exam,),
            )
        state["task"] = {"id": jid, "stage": "done", "status": "COMPLETED"}
        current.update(
            status="COMPLETED",
            stage="done",
            result_kind="layout_outline",
            layout_outline=outline,
            error=None,
            error_code=None,
            updated_at=now,
            version=current["version"] + 1,
        )
        if job.get("workbench_message_id"):
            WorkbenchUploadRepositoryMixin._upload_reply(
                conn, sid, version, job["workbench_message_id"], "APPLIED", note
            )
        conn.execute(
            "UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
            (json.dumps(current), job["exam_id"]),
        )
        conn.execute(
            "UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s",
            (json.dumps(state), sid),
        )


def finish_layout_outline(jobs, job, bundle, result):
    outline = layout_outline(job, bundle, result)
    if outline is None:
        return False
    save_layout_outline(jobs, job, outline)
    return True
