"""Explicit teacher authorization for a source-proven choice-kind regeneration."""
import re

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.repository import WorkbenchConflict
from services.workbench.snapshot import snapshot
from services.workbench.source_choice_job_revision import request_source_choice_revision
from services.workbench.source_choice_slot_retry import request_source_choice_slot_retry

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class SlotBrief(BaseModel):
    model_config = ConfigDict(extra='forbid')
    slot_id: str = Field(min_length=1, max_length=100)
    design_brief: str = Field(min_length=1, max_length=2000)
    objective: str = Field(min_length=1, max_length=500)


class SourceChoiceRevisionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    previous_job_id: str = Field(min_length=1, max_length=100)
    authorize_new_call: StrictBool
    slot_brief: SlotBrief | None = None


class SlotRetryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    previous_job_id: str = Field(min_length=1, max_length=100)
    authorize_new_call: StrictBool


@router.post('/sessions/{session_id}/source-choice-slot-retry')
def source_choice_slot_retry(session_id: str, body: SlotRetryRequest,
        if_match: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None)):
    if if_match is None or idempotency_key is None:
        raise HTTPException(428, '需要If-Match和Idempotency-Key')
    if (not re.fullmatch(r'(?:[0-9]+|"[0-9]+")', if_match)
            or not re.fullmatch(r'[A-Za-z0-9._:-]{1,200}', idempotency_key)):
        raise HTTPException(422, '版本或幂等键格式不正确')
    if body.authorize_new_call is not True:
        raise HTTPException(422, '必须明确授权新的学生卷生成')
    try:
        request_source_choice_slot_retry(session_id, int(if_match.strip('"')), idempotency_key,
                                         body.previous_job_id, body.authorize_new_call)
    except WorkbenchConflict as exc:
        raise HTTPException(412, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, '提交结果待核对；请读取原任务，不要再次提交') from exc
    return snapshot(session_id)


@router.post('/sessions/{session_id}/source-choice-revision')
def source_choice_revision(session_id: str, body: SourceChoiceRevisionRequest,
        if_match: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None)):
    if if_match is None or idempotency_key is None:
        raise HTTPException(428, '需要If-Match和Idempotency-Key')
    if (not re.fullmatch(r'(?:[0-9]+|"[0-9]+")', if_match)
            or not re.fullmatch(r'[A-Za-z0-9._:-]{1,200}', idempotency_key)):
        raise HTTPException(422, '版本或幂等键格式不正确')
    if body.authorize_new_call is not True:
        raise HTTPException(422, '必须明确授权新的学生卷生成')
    try:
        request_source_choice_revision(session_id, int(if_match.strip('"')), idempotency_key,
            body.previous_job_id, body.authorize_new_call,
            body.slot_brief.model_dump() if body.slot_brief else None)
    except WorkbenchConflict as exc:
        raise HTTPException(412, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, '提交结果待核对；请读取原任务，不要再次提交') from exc
    return snapshot(session_id)
