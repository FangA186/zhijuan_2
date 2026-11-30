"""Local-teacher presentation generation; GET requests never dispatch jobs."""
import hashlib
from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from services.api.repositories import PostgresJobRepository
from services.presentations import artifact, jobs, package
from services.presentations.material_input import FORMATS
from .exam_activity_routes import local_teacher

router = APIRouter(prefix='/v1/presentations', tags=['presentations'], dependencies=[Depends(local_teacher)])


class MaterialRef(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    id: str = Field(min_length=36, max_length=36)
    role: Literal['reference', 'requirements', 'template']


class PresentationBrief(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, strict=True)
    topic: str = Field(min_length=1, max_length=500)
    source_text: str = Field(default='', max_length=50000)
    slide_count: int = Field(default=8, ge=1, le=40)
    materials: list[MaterialRef] = Field(default_factory=list, max_length=10)
    authorize_model: StrictBool


@router.get('/capabilities')
def capabilities():
    return {'skill': 'ppt-master', 'installed': package.installed(), 'version': package.LOCK['version'],
            'commit': package.LOCK['commit'], 'engine': 'deepseek_harness', 'profile': 'quick-generate',
            'inputs': ['topic', 'source_text', 'materials'], 'file_formats': FORMATS, 'output': 'pptx'}


@router.post('/jobs', status_code=202)
def create_job(body: PresentationBrief, key: str = Header(alias='Idempotency-Key', min_length=1, max_length=150)):
    if not body.authorize_model:
        raise HTTPException(422, '生成 PPT 需要明确允许模型调用')
    if not key.strip():
        raise HTTPException(422, '幂等键不能为空')
    try:
        brief = body.model_dump(exclude={'authorize_model'})
        if not brief['materials']:
            brief.pop('materials')  # Preserve the fingerprint of existing text-only requests.
        job = jobs.enqueue(brief, key, PostgresJobRepository())
    except jobs.DifferentRequest as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, 'PPT 生成服务尚未就绪') from exc
    return jobs.public(job)


def _job(job_id):
    job = jobs.read_job(job_id, PostgresJobRepository())
    if not job:
        raise HTTPException(404, '演示任务不存在')
    return job


@router.get('/jobs/{job_id}')
def status(job_id: UUID):
    return jobs.public(_job(job_id))


@router.get('/jobs/{job_id}/file')
def download(job_id: UUID):
    job = _job(job_id)
    if job['status'] != 'COMPLETED':
        raise HTTPException(409, '演示文稿尚未生成成功')
    try:
        data = artifact.read_regular(artifact.artifact_path(str(job_id)))
    except (OSError, ValueError) as exc:
        raise HTTPException(409, '演示文件不可读取') from exc
    if hashlib.sha256(data).hexdigest() != job['artifact']['sha256']:
        raise HTTPException(409, '演示文件校验失败')
    return Response(data, media_type=artifact.MEDIA, headers={
        'Content-Disposition': f'attachment; filename="presentation-{job_id}.pptx"',
        'Cache-Control': 'private, no-store'})
