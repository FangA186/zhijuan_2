"""Persist one explanation per terminal job error; snapshots never call models."""
import json
import re
from functools import wraps
from .normalize import normalize_error
from .explainer import explain


def persist_job_error(repository, job_id):
    if not hasattr(repository, 'dsn') or not hasattr(repository, 'psycopg'):
        return
    job = repository.get_by_job_id(job_id)
    if not job or job.get('status') not in {'FAILED', 'PARTIAL_FAILED', 'RECONCILING', 'PAUSED'} or job.get('public_error'):
        return
    if job.get('job_kind') == 'presentation':
        return  # Presentation jobs publish their own error code without a second model call.
    code = job.get('error_code')
    if not isinstance(code, str) or not re.fullmatch(r'[A-Z0-9_:.-]{1,100}', code):
        code = 'BACKGROUND_TASK_' + job['status']
    message = ('任务结果尚未确认，请先核对运行记录，不要重复提交。' if job['status'] == 'RECONCILING'
               else '本次处理未能完成，已保留材料，请查看记录后重试或调整输入。')
    if code == 'DSH_OFFICE_RESOURCES_UNAVAILABLE':
        message = '文档读取组件暂不可用，请联系维护人员检查配置。材料已保留。'
    if code in {'DSH_PROVIDER_AUTH_FAILED', 'DSH_OUTPUT_TRUNCATED'}:
        from services.agent_runtime.failure_messages import failure_message
        message = failure_message(code, message)
    error = normalize_error(code=code, status=409 if job['status'] == 'RECONCILING' else 500,
                            message=message, trace_id=job_id)
    error.id = f"{job_id}:{job['version']}"
    # Claim before inference. A process interruption leaves an honest usable fallback.
    with repository.psycopg.connect(repository.dsn) as conn:
        row = conn.execute("UPDATE generation_jobs SET snapshot=jsonb_set(snapshot,'{public_error}',%s::jsonb) "
                           "WHERE snapshot->>'job_id'=%s AND snapshot->>'version'=%s "
                           "AND NOT snapshot ? 'public_error' RETURNING exam_id",
                           (json.dumps(error.to_dict()['error']), job_id, str(job['version']))).fetchone()
    if not row:
        return
    known = code in {'DSH_OFFICE_RESOURCES_UNAVAILABLE', 'DSH_PROVIDER_AUTH_FAILED', 'DSH_OUTPUT_TRUNCATED'}
    rendered = (error if known else explain(error)).to_dict()['error']
    with repository.psycopg.connect(repository.dsn) as conn:
        conn.execute("UPDATE generation_jobs SET snapshot=jsonb_set(snapshot,'{public_error}',%s::jsonb) "
                     "WHERE snapshot->>'job_id'=%s AND snapshot->'public_error'->>'id'=%s",
                     (json.dumps(rendered), job_id, error.id))


def explain_job_failure(function):
    @wraps(function)
    def wrapped(job_id, *, repository=None, **kwargs):
        from services.api.repositories import PostgresJobRepository
        repo = repository or PostgresJobRepository()
        try:
            return function(job_id, repository=repo, **kwargs)
        finally:
            try:
                persist_job_error(repo, job_id)
            except Exception:
                # Failure of reporting must never rerun the original job.
                pass
    return wrapped
