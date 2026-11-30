"""Explicit student-only failed-slot retry; never replan or resend an unknown run."""
import copy
import hashlib
import json
from datetime import datetime, timezone

from services.api.repositories import PostgresJobRepository
from services.hermes_adapter.http_adapter import HermesHttpAdapter
from .repository import WorkbenchRepository
from .generation_retry_evidence import failed_slots, failure_evidence


def check_retry_session(session, job):
    failed_slots(job)
    state = session['state']
    if (session['exam_id'] != job['exam_id'] or job.get('workbench_session_id') != session['session_id']
            or (state.get('task') or {}).get('id') != job['job_id']
            or (state.get('workflow') or {}).get('generation_job_id') != job['job_id']):
        raise ValueError('当前会话或生成任务已变化，不能重新调用')


def failed_results(repo, job):
    ids = [slot['slot_id'] for slot in failed_slots(job)]
    with repo.psycopg.connect(repo.dsn) as conn:
        rows = conn.execute('SELECT slot_id,candidate,validation,revision FROM generation_job_results '
                            'WHERE job_id=%s AND slot_id=ANY(%s)', (job['job_id'], ids)).fetchall()
    return {row[0]: {'candidate': row[1], 'validation': row[2], 'revision': row[3]} for row in rows}


def request_failed_generation_retry(session_id, version, key, job_id, authorize_new_call, *, repository=None, transport=None):
    if authorize_new_call is not True:
        raise ValueError('必须明确授权新的失败题调用')
    repo = repository or PostgresJobRepository()
    digest = hashlib.sha256(json.dumps([session_id, version, job_id, 'retry-failed-generation', True]).encode()).hexdigest()
    job = repo.get_by_job_id(job_id)
    if not job or job.get('workbench_session_id') != session_id:
        raise ValueError('生成任务不存在或不属于当前会话')
    for prior in job.get('failed_generation_retries', []):
        if prior.get('request_key') == key:
            if prior.get('request_hash') != digest:
                raise ValueError('Idempotency-Key 冲突')
            return job
    session = WorkbenchRepository(repo).get(session_id)
    if not session or session['version'] != version:
        raise ValueError('会话版本已变化')
    check_retry_session(session, job)
    results = failed_results(repo, job)
    proofs = failure_evidence(job, results, transport or HermesHttpAdapter())
    from .generation_retry_repository import admit_failed_generation_retry
    return admit_failed_generation_retry(repo, session, job, results, proofs, key, digest)


def generation_retry_projection(data, job, *, repository=None, transport=None):
    if not job or job.get('job_kind') in {'template_parse', 'planning', 'workbench_message'}:
        return None
    result = {'eligible': False, 'generation_job_id': job.get('job_id'), 'job_version': job.get('version'),
              'reason': '仅当前学生卷终态失败题且原调用已明确结束时可授权新尝试。'}
    if job.get('status') != 'PARTIAL_FAILED':
        return result
    try:
        check_retry_session(data, job)
        repo = repository or PostgresJobRepository()
        results = failed_results(repo, job)
        failure_evidence(job, results, transport or HermesHttpAdapter())
        from .generation_retry_repository import assert_retry_frozen
        with repo.psycopg.connect(repo.dsn) as conn:
            assert_retry_frozen(conn, data, job)
    except Exception:
        return result
    return {**result, 'eligible': True, 'reason': '仅重新生成失败题；已保存好题保留，可能再次计费，旧费用仍按原记录核对。'}
