"""Explicit, local-teacher-only AI interpretation and confirmation actions."""
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .exam_activity_routes import local_teacher
from services.requirements.repository import RequirementsRepository
from services.requirements.input import prepare_input
from services.workbench.repository import WorkbenchConflict

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class InterpretRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    values: dict
    authorize_model: bool
    budget_tokens: int | None = Field(default=None, ge=1, le=100000000)


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    job_id: str = Field(min_length=1, max_length=100)
    proposal_hash: str = Field(min_length=64, max_length=64)
    values: dict
    authorize_generation: bool = False
    acknowledge_source_completeness: bool = False


def key_value(key):
    if not key or len(key) > 150: raise HTTPException(422, '需要有效Idempotency-Key')
    return key


@router.post('/sessions/{session_id}/requirements/interpret', status_code=202)
def interpret(session_id: str, body: InterpretRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    key_value(key)
    if body.authorize_model is not True: raise HTTPException(422, '需要明确允许AI理解调用')
    repo = RequirementsRepository()
    session = repo.session(session_id)
    if not session or session['exam_id'] == 'current': raise HTTPException(404, '需要独立工作会话')
    try:
        frozen = prepare_input(session, body.values)
        from services.workbench.execution_runtime import require_background
        require_background(session_id, 'requirements:' + key, 'message')
        repo.admit(session_id, body.target_version, key, frozen, body.budget_tokens)
    except WorkbenchConflict as exc: raise HTTPException(409, str(exc)) from exc
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    from services.workbench.snapshot import snapshot
    return snapshot(session_id)


@router.post('/sessions/{session_id}/requirements/confirm')
def confirm_requirements(session_id: str, body: ConfirmRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    key_value(key)
    try:
        from services.requirements.confirmation import confirm
        session = confirm(session_id, body.target_version, body.job_id, body.proposal_hash, body.values, key)
        if body.authorize_generation:
            from services.workbench.guidance_submission import submit_guidance_values
            workflow = session['state'].get('workflow') or {}
            continuation = 'requirements-' + body.job_id
            if workflow.get('updated_by') != 'guidance:' + continuation:
                submit_guidance_values(session_id, session['version'], {**body.values, 'interpretation_id': body.job_id},
                                       True, body.acknowledge_source_completeness, continuation)
    except WorkbenchConflict as exc: raise HTTPException(409, str(exc)) from exc
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    from services.workbench.snapshot import snapshot
    return snapshot(session_id)


class RecoveryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    job_id: str = Field(min_length=1, max_length=100)
    authorize_model: bool = False
    budget_tokens: int | None = Field(default=None, ge=1, le=100000000)


@router.post('/sessions/{session_id}/requirements/reconcile')
def reconcile_requirements(session_id: str, body: RecoveryRequest):
    from services.requirements.recovery import recover
    try: recover(session_id, body.target_version, body.job_id)
    except ValueError as exc: raise HTTPException(409, str(exc)) from exc
    from services.workbench.snapshot import snapshot
    return snapshot(session_id)


@router.post('/sessions/{session_id}/requirements/resume')
def resume_requirements(session_id: str, body: RecoveryRequest):
    if not body.authorize_model: raise HTTPException(422, '继续处理可能调用AI，需要明确授权')
    from services.requirements.recovery import resume
    try: resume(session_id, body.target_version, body.job_id, body.budget_tokens)
    except ValueError as exc: raise HTTPException(409, str(exc)) from exc
    from services.workbench.snapshot import snapshot
    return snapshot(session_id)


class CurriculumSelectionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    textbooks: list[dict] = Field(max_length=30)


@router.post('/sessions/{session_id}/curriculum-selection')
def save_curriculum_selection(session_id: str, body: CurriculumSelectionRequest,
                              key: str | None = Header(None, alias='Idempotency-Key')):
    key_value(key)
    from services.workbench.curriculum_selection import save_selection
    try: save_selection(session_id, body.target_version, body.textbooks, key)
    except WorkbenchConflict as exc: raise HTTPException(409, str(exc)) from exc
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    from services.workbench.snapshot import snapshot
    return snapshot(session_id)
