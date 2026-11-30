"""Prepare, inspect and explicitly adopt a reference Word layout revision."""
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import Response
from typing import Literal
from pydantic import Field, StrictBool
from .exam_activity_routes import local_teacher
from .workbench_draft_routes import ModeRequest, _call, _key
from services.draft_first.repository import DraftRepository

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class LayoutRequest(ModeRequest):
    authorize_model: StrictBool
    output_format: Literal['word', 'word_pdf'] = 'word_pdf'
    scoring_not_applicable: StrictBool = False


def layout_job(sid, job_id):
    job = DraftRepository().jobs.get_by_job_id(job_id)
    if not job or job.get('session_id') != sid or job.get('job_kind') != 'draft_layout':
        raise HTTPException(404, '版式任务不存在')
    return job


@router.post('/sessions/{sid}/layout-jobs', status_code=202)
def prepare(sid: str, body: LayoutRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    from services.workbench.execution_runtime import require_background
    require_background(sid, 'draft-layout:' + _key(key), 'message')
    job_id = _call(lambda: DraftRepository().admit_layout(
        sid, body.target_version, _key(key), output_format=body.output_format,
        authorize_model=body.authorize_model, scoring_not_applicable=body.scoring_not_applicable))
    return {'job_id': job_id, **DraftRepository().paper(sid)}


@router.get('/sessions/{sid}/layout-jobs/{job_id}')
def status(sid: str, job_id: str):
    job = layout_job(sid, job_id)
    visual = (job.get('result') or {}).get('visual_review') or job.get('visual_review')
    return {'job_id': job_id, 'format': job['input'].get('format') or 'word_pdf',
            'status': job['status'], 'error': job.get('error'),
            'quality': (job.get('result') or {}).get('quality'),
            'content_revision': job['input']['content']['revision'],
            'visual_review': visual,
            'previews': [{'format': 'pdf' if a['media_type'] == 'application/pdf' else 'docx',
                'url': f'/v1/workbench/sessions/{sid}/layout-jobs/{job_id}/preview/{i}'}
                for i, a in enumerate((job.get('result') or {}).get('previews', []))]}


@router.get('/sessions/{sid}/layout-jobs/{job_id}/preview/{index}')
def preview(sid: str, job_id: str, index: int):
    from hashlib import sha256
    from services.template_search.storage import TemplateFileStore
    job = layout_job(sid, job_id)
    files = (job.get('result') or {}).get('previews', [])
    if index < 0 or index >= len(files):
        raise HTTPException(404, '预览尚未生成')
    asset = files[index]
    raw = TemplateFileStore().read(asset['storage_key'])
    if sha256(raw).hexdigest() != asset['sha256']:
        raise HTTPException(409, '预览文件完整性检查失败')
    extension = 'pdf' if asset['media_type'] == 'application/pdf' else 'docx'
    return Response(raw, media_type=asset['media_type'], headers={
        'Content-Disposition': f'inline; filename="reference-layout-preview.{extension}"'})


class ContinueReviewRequest(ModeRequest):
    content_revision: int = Field(ge=1)
    candidate_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    authorize_model: StrictBool


@router.post('/sessions/{sid}/layout-jobs/{job_id}/continue-review', status_code=202)
def continue_review(sid: str, job_id: str, body: ContinueReviewRequest,
                    key: str | None = Header(None, alias='Idempotency-Key')):
    if body.authorize_model is not True:
        raise HTTPException(422, '继续视觉复核会消耗模型tokens，需要明确授权')
    if (layout_job(sid, job_id)['input'].get('format') or 'word_pdf') == 'word':
        raise HTTPException(409, 'Word-only预览不进入AI视觉复核；请另请求Word+PDF版式复核')
    from services.workbench.execution_runtime import require_background
    require_background(sid, 'draft-layout-continue:' + _key(key), 'message')
    identifier = _call(lambda: DraftRepository().continue_layout_review(
        sid, body.target_version, _key(key), job_id, body.content_revision,
        body.candidate_sha256, body.authorize_model))
    return {'job_id': identifier, **DraftRepository().paper(sid)}


@router.post('/sessions/{sid}/layout-jobs/{job_id}/adopt')
def adopt(sid: str, job_id: str, body: ModeRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    _call(lambda: DraftRepository().adopt_layout(sid, body.target_version, _key(key), job_id))
    return DraftRepository().paper(sid)


@router.post('/sessions/{sid}/standard-layout')
def standard(sid: str, body: ModeRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    _call(lambda: DraftRepository().select_standard_layout(sid, body.target_version, _key(key)))
    return DraftRepository().paper(sid)


class RebuildRequest(ModeRequest):
    allow_content_rebind: StrictBool = False
    authorize_model: StrictBool = False
    output_format: Literal['word', 'word_pdf'] | None = None
    scoring_not_applicable: StrictBool | None = None


@router.post('/sessions/{sid}/layout-jobs/{job_id}/rebuild', status_code=202)
def rebuild(sid: str, job_id: str, body: RebuildRequest, key: str | None = Header(None, alias='Idempotency-Key')):
    from services.workbench.execution_runtime import require_background
    require_background(sid, 'draft-layout-rebuild:' + _key(key), 'message')
    previous = layout_job(sid, job_id)
    output_format = body.output_format or previous['input'].get('format') or 'word_pdf'
    not_applicable = body.scoring_not_applicable
    if not_applicable is None:
        not_applicable = bool(previous['input'].get('scoring_not_applicable'))
    identifier = _call(lambda: DraftRepository().admit_layout(
        sid, body.target_version, _key(key), previous_job_id=job_id,
        allow_content_rebind=body.allow_content_rebind, authorize_model=body.authorize_model,
        output_format=output_format, scoring_not_applicable=not_applicable))
    return {'job_id': identifier, **DraftRepository().paper(sid)}
