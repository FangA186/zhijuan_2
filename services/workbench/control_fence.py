"""Interrupted jobs may settle usage but must not execute or apply late output."""


def settle_interruption(repo, job, result=None):
    current = repo.get_by_job_id(job['job_id']) or {}
    if not current.get('control_interrupt'): return False
    if result is not None and result.status in {'UNKNOWN', 'TIMED_OUT'}: return True
    expected = current['version']
    current.update(status='CANCELLED', stage='cancelled', stop_requested=True)
    if result is not None and result.usage: current['usage'] = dict(result.usage)
    try: repo.replace(current, expected)
    except RuntimeError: pass
    return True


def assert_replacement(job):
    if job.get('control_interrupt') and job.get('status') in {'RUNNING', 'QUEUED', 'COMPLETED'}:
        raise RuntimeError('任务已请求中断，禁止重新执行或应用旧结果')
