"""Append supplementary materials after the reference paper; the upload itself calls no model."""
from __future__ import annotations
from services.upload_limits import MAX_BASE64_CHARACTERS

from services.upload_limits import MAX_FILE_BYTES
import base64

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.repository import WorkbenchConflict

router = APIRouter(prefix="/v1/workbench/sessions", dependencies=[Depends(local_teacher)])


class SupplementaryFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=180)
    content_base64: str = Field(min_length=1, max_length=MAX_BASE64_CHARACTERS)
    material_text: str = Field(default="", max_length=20000)


class SupplementaryUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    files: list[SupplementaryFile] = Field(min_length=1, max_length=10)
    text: str = Field(default="", max_length=8000)


@router.post("/{session_id}/supplementary-uploads")
def upload_supplementary(session_id: str, body: SupplementaryUploadRequest,
                         idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    if not idempotency_key or len(idempotency_key) > 200:
        raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    files = []
    for item in body.files:
        try:
            raw = base64.b64decode(item.content_base64, validate=True)
        except Exception as exc:
            raise HTTPException(422, f"{item.filename}：内容不是合法的 base64") from exc
        if len(raw) > MAX_FILE_BYTES:
            raise HTTPException(422, "单个文件超过50MB")
        files.append((item.filename, raw))
    texts = {item.filename: item.material_text for item in body.files if item.material_text.strip()}
    from services.workbench.supplementary_append import append_supplementary
    try:
        return append_supplementary(session_id, body.target_version, files, idempotency_key,
                                    body.text.strip(), texts)
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "补充资料保存失败，请重试") from exc


@router.post("/{session_id}/retry-upload", status_code=202)
def retry_upload(session_id: str, idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    """Re-run a failed reference upload from the bytes already stored."""
    if not idempotency_key or len(idempotency_key) > 200:
        raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    from services.workbench.retry_upload import retry_failed_upload
    try:
        return retry_failed_upload(session_id, idempotency_key)
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "重试失败，请稍后再试") from exc
