"""Draft-first generation, element operations, scoring and revision transport."""
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from .exam_activity_routes import local_teacher
from .workbench_scoring_apply_routes import router as scoring_apply_router
from services.draft_first.repository import DraftRepository
from services.workbench.repository import WorkbenchConflict

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])
router.include_router(scoring_apply_router)


class ModeRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)


class DraftJobRequest(ModeRequest):
    values: dict
    authorize_model: StrictBool


class OperationRequest(ModeRequest):
    operation_id: str = Field(min_length=1, max_length=200, pattern=r'^[A-Za-z0-9._:-]+$')
    base_content_revision: int = Field(ge=1)
    base_scoring_revision: int = Field(ge=0)
    target_node_ids: list[str] = Field(max_length=100)
    intent: Literal['ASK', 'MODIFY', 'SCORING']
    instruction: str = Field(min_length=1, max_length=10000)
    referenced_file_ids: list[str] = Field(default_factory=list, max_length=20)
    authorize_model: StrictBool


class ApplyRequest(ModeRequest):
    pass


class AcceptPartialRequest(ModeRequest):
    content_revision: int = Field(ge=1)


def _key(key):
    if not key or len(key) > 200:
        raise HTTPException(422, '需要有效Idempotency-Key')
    return key


def _call(action):
    try:
        return action()
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/sessions/{sid}/draft-mode')
def enable_draft(sid: str, body: ModeRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    _call(lambda: DraftRepository().enable(sid, body.target_version, _key(key)))
    return DraftRepository().paper(sid)


@router.post('/sessions/{sid}/draft-jobs', status_code=202)
def generate_draft(sid: str, body: DraftJobRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    if body.authorize_model is not True:
        raise HTTPException(422, '生成初稿需要明确允许AI调用')
    from services.draft_first.input import prepare_draft_input
    from services.workbench.repository import WorkbenchRepository
    session = WorkbenchRepository().get(sid)
    if not session:
        raise HTTPException(404, '工作会话不存在')
    if session['state'].get('workflow_mode')=='draft_first_v1':
        raise HTTPException(409,'请先保存考试设置，再到AI出题页开始生成')
    frozen = _call(lambda: prepare_draft_input(session, body.values))
    from services.workbench.execution_runtime import require_background
    require_background(sid, 'draft:' + _key(key), 'message')
    job_id = _call(lambda: DraftRepository().admit_generation(sid, body.target_version, key, frozen))
    return {'job_id': job_id, **DraftRepository().paper(sid)}


@router.get('/sessions/{sid}/paper')
def get_paper(sid: str):
    return _call(lambda: DraftRepository().paper(sid))


@router.post('/sessions/{sid}/draft-accept-partial')
def accept_partial(sid: str, body: AcceptPartialRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    _call(lambda: DraftRepository().accept_partial(sid, body.target_version, body.content_revision, _key(key)))
    return DraftRepository().paper(sid)


@router.post('/sessions/{sid}/paper-operations', status_code=202)
def paper_operation(sid: str, body: OperationRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    return _operation(sid, body, key)


@router.post('/sessions/{sid}/scoring-proposals', status_code=202)
def scoring_proposal(sid: str, body: OperationRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    if body.intent != 'SCORING':
        raise HTTPException(422, '评分提案intent必须为SCORING')
    return _operation(sid, body, key)


def _operation(sid, body, key):
    if body.authorize_model is not True:
        raise HTTPException(422, '元素问答、修改或评分需要明确允许AI调用')
    if _key(key) != body.operation_id:
        raise HTTPException(422, 'Idempotency-Key必须等于operation_id')
    from services.workbench.execution_runtime import require_background
    require_background(sid, 'draft-operation:' + key, 'message')
    request = body.model_dump(exclude={'target_version', 'authorize_model'})
    operation_id = _call(lambda: DraftRepository().admit_operation(sid, body.target_version, key, request))
    return {'operation_id': operation_id, **DraftRepository().paper(sid)}


@router.post('/sessions/{sid}/edit-proposals/{operation_id}/apply')
def apply_edit(sid: str, operation_id: str, body: ApplyRequest,
               key: str | None = Header(None, alias='Idempotency-Key')):
    result = _call(lambda: DraftRepository().apply_edit(sid, body.target_version, operation_id, _key(key)))
    return {'result': result, **DraftRepository().paper(sid)}


@router.post('/sessions/{sid}/paper-revisions/{revision}/restore')
def restore_revision(sid: str, revision: int, body: ApplyRequest,
                     key: str | None = Header(None, alias='Idempotency-Key')):
    result = _call(lambda: DraftRepository().restore(sid, body.target_version, revision, _key(key)))
    return {'result': result, **DraftRepository().paper(sid)}
