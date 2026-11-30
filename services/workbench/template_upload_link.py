"""Join accepted template uploads to their locked workbench session transaction."""
import json


def lock_workbench_upload(conn, job, *, snapshot=None):
    session_id = job.get("workbench_session_id")
    if not session_id: return None
    from services.template_documents.repository import DraftConflict
    session = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE",
                           (session_id,)).fetchone()
    if not session: raise FileNotFoundError("工作会话不存在")
    if session[0] != job.get("workbench_target_version"):
        raise DraftConflict("工作会话版本已变化，请重新读取后再上传")
    if job.get('input_revision_id'):
        revision = session[1].get('input_revision') or {}
        if revision.get('id') != job['input_revision_id'] or revision.get('status') != 'DRAFT':
            raise DraftConflict('修订已变化或已提交处理')
    from .workflow_policy import workflow_busy
    if workflow_busy(session[1]): raise DraftConflict("当前会话整卷流程仍在执行或待核对")
    task = session[1].get("task") or {}
    actual = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                           (task.get("id"),)).fetchone() if task.get("id") else None
    status = actual[0].get("status") if actual else task.get("status")
    if status in {"QUEUED", "RUNNING", "RECONCILING"}:
        raise DraftConflict("当前工作区任务仍在执行或待对账")
    if job.get('source_purpose_digest'):
        from .upload_source_purposes import validate_purpose_snapshot
        validate_purpose_snapshot(snapshot, job)
    if job.get('referenced_file_ids') or job.get('pending_file_references'):
        from .file_reference_admission import resolve_upload_references
        resolve_upload_references(conn, job, snapshot=snapshot)
    if session[1].get('curriculum_selection'):
        import copy
        job['curriculum_selection'] = copy.deepcopy(session[1]['curriculum_selection'])
    return (session_id, session[1])


def link_workbench_upload(conn, session, snapshot, job):
    if not session: return
    session_id, prior_state = session
    for ref in snapshot["file_refs"]:
        file = {"id": ref["asset_id"], "kind": "original", "name": ref["filename"], "version": None,
            "status": "READY", "media_type": ref["media_type"], "template_id": snapshot["template_id"]}
        if ref.get('source_purpose'):
            file.update(source_purpose=ref['source_purpose'], upload_index=ref['upload_index'])
        conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES (%s,%s,'original',%s::jsonb)",
                     (ref["asset_id"], session_id, json.dumps(file, ensure_ascii=False)))
    state = dict(prior_state)
    state.pop('mineru_outline', None)
    state.pop('interruption', None)
    if job.get('input_revision_id'):
        state['input_revision'] = {**state['input_revision'], 'status': 'APPLIED', 'job_id': job['job_id']}
        state['material_text_overrides'] = job.get('material_text_overrides', {})
    state.pop('upload_source_context', None)
    if job.get('automatic_supplementary_indexes'):
        state['upload_source_context'] = {'template_id': snapshot['template_id'],
            'source_revision': job['source_revision'], 'source_purpose_digest': job['source_purpose_digest']}
    state["task"] = {"id": job["job_id"], "status": "QUEUED", "stage": "queued", "progress": 0}
    message_id = job.get("workbench_message_id")
    if message_id:
        now = job["created_at"]
        message = {"id": message_id, "role": "user", "text": job.get("workbench_text", ""),
            "created_at": now, "attachments": [{"asset_id": item["asset_id"], "name": item["filename"]}
                for item in snapshot["file_refs"]],
            "execution": {"status": "PENDING", "summary": "参考卷已接收，正在进行隔离结构解析。", "version": job["workbench_target_version"]}}
        if job.get('file_references'):
            message['file_references'] = job['file_references']
        conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) VALUES (%s,%s,%s,%s,%s::jsonb)",
            (message_id, session_id, job["workbench_target_version"], job["request_hash"], json.dumps(message, ensure_ascii=False)))
    conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                 (json.dumps(state), session_id))
