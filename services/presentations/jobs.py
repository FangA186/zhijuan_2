"""Presentation jobs share the durable PostgreSQL outbox, but never create an exam."""
from datetime import datetime, timezone
import hashlib
import json
from uuid import NAMESPACE_URL, uuid5

from services.api.repositories import PostgresJobRepository
from . import artifact, engine, package, materials


def _now():
    return datetime.now(timezone.utc).isoformat()


class DifferentRequest(ValueError):
    pass


def enqueue(brief, key, repo):
    digest = hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    job_id = str(uuid5(NAMESPACE_URL, 'zhijuan:presentation:v1:' + key))
    storage_id = 'presentation:' + job_id
    with repo.psycopg.connect(repo.dsn) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (storage_id,))
        row = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s', (storage_id,)).fetchone()
        if row:
            if row[0].get('request_hash') != digest:
                raise DifferentRequest('同一幂等键已用于其他演示请求')
            return row[0]
        if brief.get('materials'):
            materials.resolve(brief['materials'])
        if not package.installed():
            raise RuntimeError('PPT Master 尚未安装')
        now = _now()
        job = dict(job_id=job_id, exam_id=storage_id, job_kind='presentation', status='QUEUED',
                   version=1, created_at=now, updated_at=now, brief=brief, request_hash=digest,
                   skill_commit=package.LOCK['commit'])
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES(%s,%s::jsonb)',
                     (storage_id, json.dumps(job, ensure_ascii=False)))
        conn.execute('INSERT INTO generation_job_outbox(job_id,event_type) VALUES(%s,%s)', (job_id, 'dispatch:1'))
    return job


def read_job(job_id, repo):
    job = repo.get_by_job_id(str(job_id))
    return job if job and job.get('job_kind') == 'presentation' else None


def public(job):
    view = {key: job[key] for key in ('job_id', 'status', 'created_at', 'updated_at', 'skill_commit')}
    if job.get('error_code'):
        view['error_code'] = job['error_code']
    if job['status'] == 'COMPLETED':
        view.update(artifact=job['artifact'], download_url=f"/v1/presentations/jobs/{job['job_id']}/file")
    return view


def run(job_id, repository=None, generate=None):
    repo = repository or PostgresJobRepository()
    job = read_job(job_id, repo)
    if not job or job['status'] != 'QUEUED':
        return
    try:
        job = repo.replace({**job, 'status': 'RUNNING'}, job['version'])
    except RuntimeError:  # Another delivery claimed this job first.
        return
    try:
        if job['skill_commit'] != package.LOCK['commit']:
            raise ValueError('PPT_MASTER_VERSION_CHANGED')
        data, usage = (generate or engine.generate)(job)
        receipt = artifact.publish(job_id, data, job['brief']['slide_count'])
        result = dict(status='COMPLETED', artifact=receipt, usage=usage)
    except engine.OutcomeUnknown:
        result = dict(status='RECONCILING', error_code='DSH_TERMINAL_UNKNOWN')
    except Exception as exc:
        public_codes = {'DSH_TURN_FAILED', 'DSH_PROVIDER_NOT_CONFIGURED', 'PPTX_SLIDE_COUNT_MISMATCH',
                        'INVALID_PPTX_PACKAGE', 'INVALID_EDITABLE_PPTX', 'PPT_MASTER_NOT_INSTALLED',
                        'PPT_MASTER_VERSION_CHANGED', 'INVALID_PPT_MASTER_RECEIPT', 'PRESENTATION_MATERIAL_CHANGED',
                        'PRESENTATION_TEMPLATE_MISMATCH',
                        'DSH_PROVIDER_AUTH_FAILED', 'DSH_OUTPUT_TRUNCATED'}
        code = str(exc)
        result = dict(status='FAILED', error_code=code if code in public_codes else 'PRESENTATION_GENERATION_FAILED')
    repo.replace({**job, **result}, job['version'])
