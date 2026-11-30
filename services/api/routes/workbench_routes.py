"""Versioned local workbench transport; all writes stay behind local_teacher."""
from __future__ import annotations

from services.upload_limits import MAX_FILE_BYTES
import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.repository import WorkbenchConflict, WorkbenchRepository
from services.workbench.snapshot import snapshot as _snapshot
from services.workbench.uploads import upload_structure
from services.template_documents.repository import DraftConflict
from services.workbench.execution_runtime import require_background
import base64

router = APIRouter(prefix="/v1/workbench", dependencies=[Depends(local_teacher)])


from .workbench_request_models import MessageRequest, UploadFile, UploadRequest, UndoRequest, SessionNameRequest


@router.get("/sessions")
def list_sessions():
    return {"items": WorkbenchRepository().list()}


@router.put("/sessions/{session_id}/title")
def rename_session(session_id: str, body: SessionNameRequest):
    try:
        if not WorkbenchRepository().rename_session(session_id, body.target_version, body.title):
            raise HTTPException(404, "工作会话不存在")
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"title": body.title}


@router.get("/sessions/current")
def current_session(): return _snapshot("current")


@router.get("/sessions/{session_id}")
def get_session(session_id: str): return _snapshot(session_id)


@router.get("/sessions/{session_id}/files/{file_id}")
def get_generated_file(session_id: str, file_id: str):
    from urllib.parse import quote
    from uuid import UUID
    from services.template_search.storage import TemplateFileStore
    record = WorkbenchRepository().get_file_registration(file_id)
    if (not isinstance(record, dict) or record.get("session_id") != session_id
            or record.get("kind") != "generated" or record.get("status") != "READY"
            or record.get("audience") not in {"student", "teacher_listening"}
            or record.get("job_id") != record.get("template_id")):
        raise HTTPException(404, "文件不存在")
    try:
        if str(UUID(file_id)) != file_id or str(UUID(record["template_id"])) != record["template_id"]:
            raise ValueError("bad UUID")
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(404, "文件不存在")
    name = record.get("name")
    if not isinstance(name, str) or not name or len(name) > 180:
        raise HTTPException(404, "文件不存在")
    if record.get("media_type") == "audio/mpeg":
        from services.listening_tts.storage import read as read_audio
        try:
            content = read_audio(record.get("storage_key"))
        except (OSError, ValueError):
            raise HTTPException(404, "文件不存在") from None
        return Response(content, media_type="audio/mpeg", headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(name, safe='')}"})
    ext = {"application/pdf": "pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx"}.get(record.get("media_type"))
    if not ext: raise HTTPException(404, "文件不存在")
    key = f"{record['template_id']}/{file_id}.{ext}"
    try: content = TemplateFileStore().read(key)
    except OSError as exc: raise HTTPException(404, "文件不存在") from exc
    return Response(content, media_type=record["media_type"], headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name, safe='')}"})


@router.post("/sessions")
def create_session(idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    if not idempotency_key or len(idempotency_key) > 200:
        raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    session_id = WorkbenchRepository().create(idempotency_key, draft_first=True)
    return _snapshot(session_id)


@router.post("/sessions/{session_id}/messages")
def send_message(session_id: str, body: MessageRequest,
                 idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    if idempotency_key != body.message_id: raise HTTPException(422, "Idempotency-Key 必须等于 message_id")
    require_background(session_id, idempotency_key, 'message')
    repo = WorkbenchRepository()
    try:
        options = {'referenced_file_ids': body.referenced_file_ids} if body.referenced_file_ids else {}
        message = repo.admit_message(session_id, body.target_version, body.message_id, body.text.strip(), body.role, **options)
    except WorkbenchConflict as exc: raise HTTPException(409, str(exc)) from exc
    except ValueError as exc: raise HTTPException(409, str(exc)) from exc
    if message is None: raise HTTPException(404, "工作会话不存在")
    return _snapshot(session_id)


@router.post("/sessions/{session_id}/uploads")
def upload_files(session_id: str, body: UploadRequest,
                 idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    session = WorkbenchRepository().get(session_id)
    if not session or not session['state'].get('draft_first'):
        require_background(session_id, idempotency_key)
    files = []
    try:
        for item in body.files:
            raw = base64.b64decode(item.content_base64, validate=True)
            if len(raw) > MAX_FILE_BYTES: raise ValueError("单个文件超过50MB")
            files.append((item.filename, raw))
        options = {}
        if body.referenced_file_ids or body.referenced_upload_indexes:
            options = {'referenced_file_ids': body.referenced_file_ids, 'referenced_upload_indexes': body.referenced_upload_indexes}
        if body.structure_upload_indexes is not None:
            options['structure_upload_indexes'] = body.structure_upload_indexes
        upload_structure(session_id, body.target_version, files, idempotency_key, body.text.strip(), **options)
    except DraftConflict as exc: raise HTTPException(409, str(exc)) from exc
    except WorkbenchConflict as exc: raise HTTPException(409, str(exc)) from exc
    except (ValueError, TypeError) as exc: raise HTTPException(422, str(exc)) from exc
    except Exception as exc: raise HTTPException(503, "模板结构解析服务暂不可用") from exc
    return _snapshot(session_id)


@router.post("/sessions/{session_id}/undo")
def undo_command(session_id: str, body: UndoRequest,
                 idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    if not idempotency_key or len(idempotency_key) > 200: raise HTTPException(422, "Idempotency-Key 必填")
    repo = WorkbenchRepository()
    replay = repo.undo_replay(session_id, body.command_id, body.target_version, idempotency_key)
    if replay is not None: return _snapshot(session_id)
    current = repo.get(session_id)
    if not current: raise HTTPException(404, "工作会话不存在")
    if current["version"] != body.target_version: raise HTTPException(409, "工作会话版本已变化")
    action = repo.undoable(session_id)
    if not action or action["command_id"] != body.command_id: raise HTTPException(409, "该修改已变化或不可撤销")
    try:
        from services.workbench.commands import apply_undo
        next_version = apply_undo(repo, session_id, body.target_version, action)
        result = repo.finish_undo(session_id, body.command_id, next_version, idempotency_key, "assistant:undo:" + idempotency_key)
        if result is None: raise HTTPException(409, "撤销目标已变化")
    except WorkbenchConflict as exc: raise HTTPException(409, str(exc)) from exc
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc: raise HTTPException(409, str(exc)) from exc
    return _snapshot(session_id)


@router.get("/sessions/{session_id}/events")
def session_events(session_id: str):
    async def stream():
        previous = None
        while True:
            try: snapshot = await asyncio.to_thread(_snapshot, session_id)
            except Exception:
                from services.public_errors.stream import error_event
                yield await error_event('WORKBENCH_STREAM_UNAVAILABLE', session_id, '工作会话暂不可用，请重新读取。')
                return
            task = snapshot["task"] or {}
            feedback = task.get("feedback") or {}
            marker = (snapshot["version"], task.get("id"), task.get("status"), task.get("stage"),
                      (snapshot.get('execution_runtime') or {}).get('ready'),
                      feedback.get("updated_at"), feedback.get("received_chars"), task.get("version"),
                      task.get("completed_slots"), task.get("total_slots"),
                      (snapshot.get("workflow") or {}).get("stage"), len(snapshot.get("files", [])),
                      (snapshot.get("reference_layout") or {}).get("status"),
                      (snapshot.get("reference_layout") or {}).get("job_status"),
                      (snapshot.get("reference_layout") or {}).get("updated_at"),
                      (snapshot.get("reference_layout") or {}).get("fit_report"),
                      ((snapshot.get("reference_layout") or {}).get("adaptation") or {}).get("status"),
                      ((snapshot.get("reference_layout") or {}).get("adaptation") or {}).get("updated_at"),
                      (snapshot.get("listening_audio") or {}).get("status"),
                      (snapshot.get("listening_audio") or {}).get("updated_at"))
            if marker != previous:
                previous = marker
                yield f"event: snapshot\ndata: {json.dumps({'version': snapshot['version']})}\n\n"
            workflow_stage = (snapshot.get("workflow") or {}).get("stage")
            active = workflow_stage in {"planning", "generating", "rendering"}
            task_active = snapshot["task"] and snapshot["task"]["status"] in {"QUEUED", "RUNNING", "RECONCILING"}
            layout_state = snapshot.get("reference_layout") or {}
            adapt_state = layout_state.get("adaptation") or {}
            layout_active = (layout_state.get("status") == "PREPARING"
                or layout_state.get("job_status") in {"QUEUED", "RUNNING"}
                or adapt_state.get("status") in {"QUEUED", "RUNNING", "RECONCILING"})
            audio_active = bool((snapshot.get("listening_audio") or {}).get("active"))
            if not active and not task_active and not layout_active and not audio_active: return
            await asyncio.sleep(1)
    return StreamingResponse(stream(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
