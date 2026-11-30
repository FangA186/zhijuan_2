"""Teacher-only answer-card upload/download, separate from reference question parsing."""
import base64
from fastapi import APIRouter, Depends, Header
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from services.upload_limits import MAX_BASE64_CHARACTERS, MAX_FILE_BYTES
from .exam_activity_routes import local_teacher
from .workbench_draft_routes import _call, _key
from services.draft_first.repository import DraftRepository
from services.draft_first.answer_template_upload import save_answer_template

router = APIRouter(prefix='/v1/workbench/sessions', dependencies=[Depends(local_teacher)])


class AnswerTemplateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    filename: str | None = Field(default=None, max_length=180)
    content_base64: str | None = Field(default=None, max_length=MAX_BASE64_CHARACTERS)


@router.post('/{sid}/answer-sheet-template')
def upload(sid: str, body: AnswerTemplateRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    def action():
        raw = base64.b64decode(body.content_base64, validate=True) if body.content_base64 is not None else None
        if raw is not None and (not raw or len(raw) > MAX_FILE_BYTES):
            raise ValueError('答题卡文件为空或超过50MB')
        if (body.filename is None) != (body.content_base64 is None):
            raise ValueError('答题卡文件名及内容必须同时提供')
        save_answer_template(DraftRepository(), sid, body.target_version, _key(key), body.filename, raw)
        return DraftRepository().paper(sid)
    return _call(action)


@router.get('/{sid}/answer-sheet-template')
def download(sid: str):
    def action():
        from services.workbench.repository import WorkbenchRepository
        from services.template_search.storage import TemplateFileStore
        from hashlib import sha256
        session = WorkbenchRepository().get(sid)
        record = (session or {}).get('state', {}).get('answer_sheet_template')
        if not record:
            raise ValueError('当前会话没有答题卡模板')
        raw = TemplateFileStore().read(record['storage_key'])
        if sha256(raw).hexdigest() != record['sha256']:
            raise ValueError('答题卡模板已变化，请重新上传')
        from urllib.parse import quote
        name = quote(record['filename'])
        return Response(raw, media_type=record['media_type'], headers={'Content-Disposition': f"attachment; filename*=UTF-8''{name}"})
    return _call(action)
