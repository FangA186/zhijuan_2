"""Explicit local teacher authorization to reuse a completed plan."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.repository import WorkbenchConflict
from services.workbench.plan_resume import resume_generation_from_plan
from services.workbench.snapshot import snapshot

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class PlanResumeRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    plan_job_id: str = Field(min_length=1, max_length=100)
    plan_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    layout_mode: Literal['reference', 'native']
    authorize_generation: StrictBool


@router.post('/sessions/{session_id}/resume-generation-from-plan')
def resume_plan(session_id: str, body: PlanResumeRequest,
                if_match: str | None = Header(default=None),
                idempotency_key: str | None = Header(default=None)):
    if if_match is None or idempotency_key is None:
        raise HTTPException(428, '需要If-Match和Idempotency-Key')
    if (not re.fullmatch(r'(?:[0-9]+|"[0-9]+")', if_match)
            or not re.fullmatch(r'[A-Za-z0-9._:-]{1,120}', idempotency_key)):
        raise HTTPException(422, '版本或幂等键格式不正确')
    try:
        resume_generation_from_plan(session_id, int(if_match.strip('"')), idempotency_key,
            body.plan_job_id, body.plan_hash, body.layout_mode, body.authorize_generation)
    except WorkbenchConflict as exc:
        raise HTTPException(412, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, '提交结果待核对；请读取原任务，不要再次提交') from exc
    return snapshot(session_id)
