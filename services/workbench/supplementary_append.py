"""Append supplementary sources to an existing reference paper, then re-run AI interpretation.

The reference paper, its parse job and its saved structure must not be touched. New files are
registered as `supplementary` originals of the same template, extracted into isolated groups of
the existing source bundle, and the requirements understanding/confirmation is invalidated so the
next `requirements/interpret` call sees every source again.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from services.template_documents.repository import TemplateDocumentRepository
from services.template_documents.parser_selection import bundle_parser, configured_parser
from services.template_search.storage import TemplateFileStore, validate_files
from .uploads import normalize_docx_packages

IMAGE_MEDIA = {"image/png", "image/jpeg"}
SUPPLEMENTARY_SUMMARY = "补充资料已保存，请重新整理并确认要求。"


def _reference_file(session):
    for file in session.get("files") or []:
        if (file.get("kind") == "original" and file.get("source_purpose") == "template"
                and file.get("status") == "READY" and file.get("template_id")):
            return file
    return None


def _supplementary_group(ref, item, extracted=None, text=None):
    if extracted is None:
        segments = ([{"source_id": f"supp-{ref['asset_id']}-text", "kind": "text", "text": text,
                      "context_only": True, "supplementary": True}] if text else [])
        assets, pages, complete, errors = [ref], [], True, []
    else:
        segments = [{**segment, "source_id": f"supp-{ref['asset_id']}-{segment['source_id']}",
                     "context_only": True, "supplementary": True}
                    for segment in extracted.get("segments", [])]
        assets = extracted.get("assets", [])
        pages = extracted.get("pages", [])
        complete = extracted.get("complete") is True
        errors = extracted.get("errors", [])
    return {"source_purpose": "supplementary", "asset_id": ref["asset_id"],
            "source_sha256": ref["sha256"], "assets": assets, "segments": segments,
            "preview_pages": pages, "complete": complete, "errors": errors}


def _request_digest(session_id, version, files, text, material_texts):
    payload = {"session_id": session_id, "version": version, "text": text,
               "files": [[name, hashlib.sha256(data).hexdigest()] for name, data in files],
               "material_texts": material_texts or {}}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def append_supplementary(session_id, target_version, files, idempotency_key, text="", material_texts=None):
    """Store supplementary files only; no model call and never a new reference parse."""
    if not idempotency_key or len(idempotency_key) > 200:
        raise ValueError("Idempotency-Key 必填且最多200字符")
    from .repository import WorkbenchConflict, WorkbenchRepository
    repo = WorkbenchRepository()
    session = repo.get(session_id)
    if not session:
        raise ValueError("工作会话不存在")
    if session['state'].get('draft_first'):
        from services.material_understanding.storage import save_supplement
        return save_supplement(session_id, target_version, files, idempotency_key, text, material_texts)
    state = session["state"]
    if session["version"] != target_version:
        raise WorkbenchConflict("会话已更新，请重新读取后再上传")
    reference = _reference_file(session)
    if not reference:
        raise ValueError("请先上传参考卷；本次只支持追加补充资料")
    if not isinstance(state.get("structure"), dict) and not state.get("mineru_outline"):
        raise ValueError("参考卷结构尚未就绪，请等待解析完成后再补充资料")
    digest = _request_digest(session_id, target_version, files, text, material_texts)
    prior = (state.get("supplementary_appends") or {}).get(idempotency_key)
    if prior:
        if prior.get("digest") != digest:
            raise ValueError("Idempotency-Key 不能用于不同上传内容")
        from .snapshot import snapshot
        return snapshot(session_id)

    prepared = validate_files(files)
    normalize_docx_packages(prepared)
    template_id = reference["template_id"]
    store = TemplateFileStore()
    engine = configured_parser()
    prepare = bundle_parser(engine)
    overrides, refs, groups = {}, [], []
    try:
        for item in prepared:
            media = item["media_type"]
            ref = {**store.save(template_id, item["filename"], item["bytes"], media), "role": "original",
                   "source_purpose": "supplementary"}
            refs.append(ref)
            if media in IMAGE_MEDIA and (engine == 'legacy' or (material_texts or {}).get(item['filename'])):
                text_for_file = (material_texts or {}).get(item["filename"], "").strip()
                if text_for_file:
                    overrides[ref["asset_id"]] = text_for_file
                groups.append(_supplementary_group(ref, item, text=text_for_file or None))
            else:
                extracted = prepare([{**item, "original_ref": ref}], template_id, store,
                                                  include_reference_layout=False)
                if engine != 'legacy' and (not extracted.get('complete') or extracted.get('errors')):
                    raise ValueError('补充资料解析未完成，请检查文件或本地解析服务。')
                groups.append({**_supplementary_group(ref, item, extracted=extracted), 'file_parser':engine})
        bundle = TemplateDocumentRepository().get_source_bundle(template_id) or {}
        supplementary = dict(bundle.get("supplementary") or {"schema_version": 1, "groups": []})
        supplementary["schema_version"] = 1
        supplementary["groups"] = [*(supplementary.get("groups") or []), *groups]
        bundle["supplementary"] = supplementary
        if not TemplateDocumentRepository().update_source_bundle(template_id, bundle):
            raise ValueError("参考卷来源已变化，请重新读取后再补充资料")
        _persist(repo, session, target_version, idempotency_key, digest, refs, overrides, text, template_id)
        try:
            _auto_reinterpret(session_id, idempotency_key)
        except Exception:
            pass
        try:
            from .scope_hint import start_full_scope
            start_full_scope(session_id)
        except Exception:
            pass
    except Exception:
        from services.template_search.storage_cleanup import remove_asset
        for ref in refs:
            remove_asset(store.root, ref["storage_key"])
        raise
    from .snapshot import snapshot
    return snapshot(session_id)


def _persist(repo, session, expected_version, key, digest, refs, overrides, text, template_id):
    from .repository import WorkbenchConflict
    session_id = session["session_id"]
    base_index = len(session.get("files") or [])
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
        row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE",
                           (session_id,)).fetchone()
        if not row:
            raise ValueError("工作会话不存在")
        if row[0] != expected_version:
            raise WorkbenchConflict("会话已更新，请重新读取后再上传")
        state = dict(row[1])
        appends = dict(state.get("supplementary_appends") or {})
        appends[key] = {"digest": digest, "asset_ids": [ref["asset_id"] for ref in refs],
                        "version": row[0] + 1}
        state["supplementary_appends"] = appends
        if overrides:
            state["material_text_overrides"] = {**(state.get("material_text_overrides") or {}), **overrides}
        state.pop("requirements_interpretation", None)
        state.pop("requirements_confirmation", None)
        workflow = dict(state.get("workflow") or {})
        for name in ("confirmed_template", "authorization", "plan_id", "generation_job_id"):
            workflow.pop(name, None)
        workflow.update(stage="specification", summary=SUPPLEMENTARY_SUMMARY)
        state["workflow"] = workflow
        for offset, ref in enumerate(refs):
            file = {"id": ref["asset_id"], "kind": "original", "name": ref["filename"], "version": None,
                    "status": "READY", "media_type": ref["media_type"], "template_id": template_id,
                    "source_purpose": "supplementary", "upload_index": base_index + offset}
            conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES (%s,%s,'original',%s::jsonb)",
                         (ref["asset_id"], session_id, json.dumps(file, ensure_ascii=False)))
        message_id = "assistant:supplement:" + key
        message = {"id": message_id, "role": "assistant", "text": SUPPLEMENTARY_SUMMARY,
                   "created_at": datetime.now(timezone.utc).isoformat(),
                   "execution": {"status": "APPLIED", "summary": SUPPLEMENTARY_SUMMARY,
                                 "version": row[0] + 1}}
        conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) "
                     "VALUES (%s,%s,%s,'',%s::jsonb) ON CONFLICT(message_id) DO NOTHING",
                     (message_id, session_id, row[0], json.dumps(message, ensure_ascii=False)))
        conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                     (json.dumps(state, ensure_ascii=False), session_id))

def _last_values(session_id):
    """Reuse the last teacher form so a supplementary upload can re-run the whole interpretation."""
    repo = WorkbenchRepository()
    with repo.psycopg.connect(repo.dsn) as conn:
        row = conn.execute(
            "SELECT snapshot->'input'->'values' FROM generation_jobs "
            "WHERE snapshot->>'session_id'=%s AND snapshot->>'job_kind'='requirements_interpretation' "
            "ORDER BY (snapshot->>'created_at') DESC LIMIT 1", (session_id,)).fetchone()
    return row[0] if row and isinstance(row[0], dict) else None


def _auto_reinterpret(session_id, key):
    """Fresh full pass over every source; silently skipped until the teacher submitted a form once."""
    values = _last_values(session_id)
    if not values:
        return False
    from services.requirements.input import prepare_input
    from services.requirements.repository import RequirementsRepository
    session = WorkbenchRepository().get(session_id)
    frozen = prepare_input(session, values)
    RequirementsRepository().admit(session_id, session["version"], "supplement:" + key, frozen, None)
    return True
