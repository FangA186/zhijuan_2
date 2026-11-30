"""Explicit AI understanding after preparation materials have been saved."""
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from .exam_activity_routes import local_teacher
from services.material_understanding.repository import UnderstandingRepository
from services.workbench.repository import WorkbenchConflict
from services.workbench.snapshot import snapshot

router = APIRouter(prefix='/v1/workbench/sessions', dependencies=[Depends(local_teacher)])


class UnderstandingRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    authorize_model: StrictBool = False


class ManualContinueRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    ignored_file_ids: list[str] = Field(default_factory=list, max_length=20)


@router.post('/{sid}/preparation/understanding', status_code=202)
def understand(sid: str, body: UnderstandingRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    if not body.authorize_model:
        raise HTTPException(422, '理解材料需要明确允许AI调用')
    from services.workbench.execution_runtime import require_background
    require_background(sid, key, 'message')
    try:
        UnderstandingRepository().admit(sid, body.target_version, key)
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return snapshot(sid)


@router.post('/{sid}/preparation/manual-continue')
def manual_continue(sid: str, body: ManualContinueRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    try:
        UnderstandingRepository().manual_continue(
            sid, body.target_version, key, ignored_file_ids=body.ignored_file_ids)
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return snapshot(sid)
