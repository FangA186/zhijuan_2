"""Explicit GET-only upstream reconciliation and separate resume admission."""
from .repository import RequirementsRepository
from .runtime import RequirementsRuntime
from .budget import ExamTokenBudget


def recover(sid, version, job_id, *, repository=None, runtime=None):
    repo = repository or RequirementsRepository()
    session, job = repo.session(sid), repo.jobs.get_by_job_id(job_id)
    if not session or session['version'] != version or not job or job.get('session_id') != sid:
        raise ValueError('会话或需求任务版本已变化')
    if not repo.current(job): raise ValueError('要求来源已变化，不能应用旧结果')
    if job['status'] != 'RECONCILING': return
    result = (runtime or RequirementsRuntime()).reconcile(job, None, None)
    update = dict(job)
    if result.status in {'UNKNOWN', 'TIMED_OUT'}:
        update['error'] = '原运行尚未结束或结果未知；没有重新调用AI'
    elif result.status == 'SUCCEEDED' or str(result.error_code).startswith('HERMES_OUTPUT_INVALID'):
        update.update(status='PAUSED', paused_reason='RECOVERED', error='已找回原结果，可继续处理；后续校验修复可能调用AI',
                      recovered_result={'status': result.status, 'payload': result.payload, 'usage': dict(result.usage), 'error_code': result.error_code})
    else:
        update.update(status='FAILED', error='原运行已经终止，未得到可用结果')
    update = repo.jobs.replace(update, job['version'])
    repo.publish(update)


def resume(sid, version, job_id, budget=None, *, repository=None):
    repo = repository or RequirementsRepository()
    session, job = repo.session(sid), repo.jobs.get_by_job_id(job_id)
    if not session or not job or job.get('session_id') != sid: raise ValueError('需求任务不存在')
    if job['status'] in {'QUEUED', 'RUNNING'}: return  # Duplicate clicks cannot dispatch another call.
    if session['version'] != version or not repo.current(job): raise ValueError('会话或要求已变化')
    if job['status'] != 'PAUSED' or job.get('paused_reason') not in {'RECOVERED', 'BUDGET', 'REVIEW_REQUIRED'}:
        raise ValueError('此任务需要修改要求后重新理解，不能盲目继续')
    if budget is not None:
        with repo.jobs.psycopg.connect(repo.jobs.dsn) as conn, conn.transaction():
            ExamTokenBudget.configure(conn, job['target_exam_id'], budget)
    updated = repo.jobs.replace({**job, 'status': 'QUEUED', 'error': None}, job['version'], dispatch=True)
    repo.publish(updated)
