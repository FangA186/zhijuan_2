"""Execute an admitted understanding once and preserve unknown outcomes."""
from .jobs import UnderstandingJobs
from services.template_documents.worker import _mutate
from services.workbench.repository import WorkbenchRepository
from .repository import UnderstandingRepository
from .runtime import UnderstandingRuntime
from .sources import collect, matches_epoch


def run_understanding(job_id, *, repository=None, runtime=None):
    jobs = UnderstandingJobs(repository)
    job = jobs.get(job_id)
    if not job or job['status'] != 'QUEUED':
        return
    version = job['version']
    from services.draft_first.repository_base import now
    job.update(status='RUNNING', stage='understanding', started_at=now(), version=version + 1)
    try:
        job = jobs.replace(job, version)
    except RuntimeError:
        return
    repo = UnderstandingRepository(jobs.jobs)
    try:
        session = WorkbenchRepository(jobs.jobs).get(job['workbench_session_id'])
        if not matches_epoch(session, job['input_epoch']):
            repo.finish(job, 'CANCELLED', error='材料已变化，请重新理解')
            return
        context, paths, _ = collect(session)
        def cancelled():
            current = jobs.get(job_id) or {}
            return current.get('stop_requested') or current.get('status') != 'RUNNING'
        def emit(event):
            if event.get('event') == 'run_admitted':
                ref = event.get('session_id')
                job.setdefault('run_ids', []).append(ref)
                _mutate(jobs, job_id, run_ids=job['run_ids'])
            data = event.get('data') if isinstance(event.get('data'), dict) else {}
            if event.get('event') == 'activity' and data.get('event') == 'run.step':
                step = data.get('step')
                if type(step) is int and 1 <= step <= 100:
                    _mutate(jobs, job_id, current_step=step)
        status, payload, error = (runtime or UnderstandingRuntime()).run(job, context, paths, emit, cancelled)
        repo.finish(job, status, payload, error)
    except Exception:
        repo.finish(job, 'FAILED', error='MATERIAL_UNDERSTANDING_FAILED')
