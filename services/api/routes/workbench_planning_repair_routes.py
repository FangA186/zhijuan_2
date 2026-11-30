"""Review a paused planning repair proposal without any model invocation."""
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .exam_activity_routes import local_teacher
from services.workbench.repository import WorkbenchConflict

router = APIRouter(prefix='/v1/workbench',dependencies=[Depends(local_teacher)])


class ProposalRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version:int=Field(ge=1)
    planning_job_id:str=Field(min_length=1,max_length=100)


@router.post('/sessions/{session_id}/planning-repair/review')
def review(session_id:str,body:ProposalRequest,key:str|None=Header(None,alias='Idempotency-Key')):
    if not key or len(key)>150:raise HTTPException(422,'需要有效Idempotency-Key')
    from services.requirements.planning_actions import review_repair_proposal
    try:review_repair_proposal(session_id,body.target_version,body.planning_job_id,key)
    except WorkbenchConflict as exc:raise HTTPException(409,str(exc)) from exc
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    from services.workbench.snapshot import snapshot
    return snapshot(session_id)
