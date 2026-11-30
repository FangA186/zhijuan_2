"""AI review, customer confirmation and fixed-version artifact delivery."""
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from .exam_activity_routes import local_teacher
from .workbench_draft_routes import ModeRequest, _call, _key
from .workbench_draft_word_preview_route import router as word_preview_router
from services.draft_first.repository import DraftRepository
from services.draft_first.paper_delivery import ANSWER_SHEET_KINDS, answer_sheet_template

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])
router.include_router(word_preview_router)


class ReviewRequest(ModeRequest):
    base_content_revision: int = Field(ge=1)
    base_scoring_revision: int = Field(ge=0)
    authorize_model: StrictBool


class ConfirmationRequest(ModeRequest):
    content_revision: int = Field(ge=1)
    base_scoring_revision: int = Field(ge=0)
    scoring_not_applicable: StrictBool = False
    dispositions: list[dict] = Field(default_factory=list, max_length=500)


class RecoverDraftRequest(ModeRequest):
    job_id: str | None = Field(default=None, max_length=64)


class ArtifactRequest(ModeRequest):
    reference_pdf_layout: StrictBool = False
    confirmation_id: str | None = None
    kinds: list[str] = Field(min_length=1, max_length=10)
    authorize_model: StrictBool = False


@router.post('/sessions/{sid}/review-jobs', status_code=202)
def review(sid: str, body: ReviewRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    if body.authorize_model is not True:
        raise HTTPException(422, 'AI检查需要明确允许模型调用')
    from services.workbench.execution_runtime import require_background
    require_background(sid, 'draft-review:' + _key(key), 'message')
    job_id = _call(lambda: DraftRepository().admit_review(sid, body.target_version, key,
        body.base_content_revision, body.base_scoring_revision))
    return {'job_id': job_id, **DraftRepository().paper(sid)}


@router.post('/sessions/{sid}/customer-confirmations')
def confirm(sid: str, body: ConfirmationRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    request = body.model_dump(exclude={'target_version'})
    result = _call(lambda: DraftRepository().confirm(sid, body.target_version, _key(key), request))
    return {'result': result, **DraftRepository().paper(sid)}


@router.post('/sessions/{sid}/recover-paused-draft')
def recover_paused_draft(sid: str, body: RecoverDraftRequest,
                         key: str | None = Header(None, alias='Idempotency-Key')):
    from services.draft_first.recovery import (RecoveryError, recover_paused_generation,
        recover_paused_generation_for_session)
    from services.workbench.repository import WorkbenchConflict
    repo = DraftRepository()
    try:
        if body.job_id:
            result = recover_paused_generation(repo, sid, body.job_id,
                                               expected_version=body.target_version)
        else:
            result = recover_paused_generation_for_session(repo, sid,
                                                           expected_version=body.target_version)
    except (RecoveryError, WorkbenchConflict) as exc:
        raise HTTPException(409, str(exc)) from exc
    return {'result': result, **repo.paper(sid)}


@router.post('/sessions/{sid}/artifact-jobs', status_code=202)
def artifacts(sid: str, body: ArtifactRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    if any(kind.startswith('teacher_answers') for kind in body.kinds) and body.authorize_model is not True:
        raise HTTPException(422, '生成教师答案需要明确允许模型调用')
    from services.workbench.execution_runtime import require_background
    require_background(sid, 'draft-artifacts:' + _key(key), 'message')
    request = body.model_dump(exclude={'target_version', 'authorize_model'})
    if ANSWER_SHEET_KINDS.intersection(body.kinds):
        if answer_sheet_template(DraftRepository().paper(sid)['spec']):
            request['authorize_answer_template_model'] = body.authorize_model
    if not request['reference_pdf_layout']:
        request.pop('reference_pdf_layout')  # Preserve historical command signatures.
    job_id = _call(lambda: DraftRepository().admit_artifacts(sid, body.target_version, _key(key), request))
    return {'job_id': job_id, **DraftRepository().paper(sid)}


@router.get('/sessions/{sid}/draft-artifacts/{artifact_id}')
def download(sid: str, artifact_id: str):
    from hashlib import sha256
    from urllib.parse import quote
    from services.template_search.storage import TemplateFileStore
    try:
        record = DraftRepository().artifact(sid, artifact_id)
        data = TemplateFileStore().read(record['storage_key'])
    except (ValueError, OSError) as exc:
        raise HTTPException(404, '文件不存在或已过期') from exc
    if len(data) != record['byte_length'] or sha256(data).hexdigest() != record['sha256']:
        raise HTTPException(409, '文件完整性校验失败，请重新构建')
    extension = 'docx' if record['media_type'].endswith('wordprocessingml.document') else 'pdf'
    filename = quote(record['kind'] + '.' + extension)
    return Response(data, media_type=record['media_type'], headers={
        'Content-Disposition': f"attachment; filename*=UTF-8''{filename}"})


