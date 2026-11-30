"""Explicit retry of a failed template-completion job; same frozen request, new call.

The retry never replays an unknown upstream run: only a job that reached a
terminal FAILED state with a known diagnostic is admitted, and the frozen
structure/args/requirements are reused so the teacher does not have to refill
the form. The previous job, its run id and its usage stay untouched.
"""
from copy import deepcopy

from services.api.repositories import PostgresJobRepository
from .repository import WorkbenchRepository

RETRYABLE_CODES = frozenset({
    'TEMPLATE_COMPLETION_RECONCILE_TIMEOUT', 'TEMPLATE_COMPLETION_QUEUE_EXPIRED',
    'TEMPLATE_COMPLETION_DEADLINE_EXPIRED', 'TEMPLATE_COMPLETION_FAILED',
    'TEMPLATE_COMPLETION_APPLY_FAILED', 'TEMPLATE_COMPLETION_INVALID'})

_REASON = '沿用已确认要求与原卷结构重新补齐；会新建一次模型调用，可能再次计费，旧运行与费用记录保留。'


def _diagnostic(job):
    for value in (job.get('diagnostic_code'), job.get('error')):
        if isinstance(value, str) and value in RETRYABLE_CODES:
            return value
    return None


def completion_retry_eligibility(job, session=None):
    """Content-free projection: only the current terminal completion job qualifies."""
    job = job or {}
    request = job.get('template_completion')
    code = _diagnostic(job)
    result = {'eligible': False, 'job_id': job.get('job_id'), 'error_code': code,
              'reason': '仅已结束且可重开的“题型与分值补齐”任务可重新提交。'}
    if (job.get('job_kind') != 'workbench_message' or not isinstance(request, dict)
            or job.get('status') != 'FAILED' or not code or job.get('stop_requested')):
        return result
    if session is not None:
        state = session.get('state') or {}
        if ((state.get('task') or {}).get('id') != job.get('job_id')
                or state.get('structure') != request.get('structure')):
            return {**result, 'reason': '原卷结构或当前任务已变化，请重新核对要求后再提交。'}
    return {**result, 'eligible': True, 'reason': _REASON}


def _current_spec_revision(repo, exam_id):
    with repo.psycopg.connect(repo.dsn) as conn:
        row = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s', (exam_id,)).fetchone()
    return (row[0] if row else {}).get('spec_revision', 0)


def request_completion_retry(session_id, version, key, job_id, authorize_new_call, *, repository=None):
    if authorize_new_call is not True:
        raise ValueError('必须明确授权新的补齐调用')
    if not isinstance(key, str) or not key.strip() or len(key) > 200:
        raise ValueError('Idempotency-Key 必填且最多200字符')
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    if (not job or job.get('session_id') != session_id
            or job.get('job_kind') != 'workbench_message'
            or not isinstance(job.get('template_completion'), dict)):
        raise ValueError('补齐任务不存在或不属于当前会话')
    session = WorkbenchRepository(repo).get(session_id)
    if not session or session['version'] != version:
        raise ValueError('会话版本已变化，请重新读取')
    check = completion_retry_eligibility(job, session)
    if not check['eligible']:
        raise ValueError(check['reason'])
    if _current_spec_revision(repo, session['exam_id']) != job.get('base_spec_revision'):
        raise ValueError('确认要求已更新；请重新提交要求后再补齐，不能沿用旧要求')
    request = deepcopy(job['template_completion'])
    message_id = f'completion-retry:{key}:template-completion'
    text = '重新补齐题型与分值（沿用已确认要求与原卷结构）。'
    # admit_message already treats message_id as the idempotency key and refuses
    # a reused key with different content, so no second digest is kept here.
    snapshot = repo.admit_message(session_id, version, message_id, text, 'teacher',
                                  template_completion=request)
    if snapshot is None:
        raise ValueError('工作会话不存在')
    return snapshot
