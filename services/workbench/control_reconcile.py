"""GET-only terminal confirmation for interrupted runs; never replay or apply output."""
from .control_repository import ControlRepository


def pending_runs(job):
    if job.get('job_kind') == 'material_understanding':
        refs = job.get('run_ids') or []
        if refs != [f"{job['job_id']}:understanding:{n}" for n in range(1, len(refs) + 1)]:
            return []
        return [(ref, 'material_understanding') for ref in refs]
    if job.get('hermes_run_id') or job.get('run_id'):
        return [(job.get('hermes_run_id') or job['run_id'], 'parser' if job.get('job_kind') == 'template_parse' else 'author')]
    if str(job.get('job_kind') or '').startswith('draft_'):
        task_ref = (job.get('active_request') or {}).get('task_ref')
        if task_ref:
            return [(task_ref, job['job_kind'])]
    from services.api.job_attempts import generation_ref
    result = []
    for slot in job.get('slots', []):
        if slot.get('status') != 'AUTHORING': continue
        prefix = generation_ref(job['job_id'], slot) + ':'
        refs = [r for r in (job.get('run_refs', {}).get(slot['slot_id']) or {}).values()
            if str(r.get('task_ref', '')).startswith(prefix)]
        if not refs or any(not r.get('run_id') for r in refs): return []
        for ref in refs:
            phase = ref['task_ref'][len(prefix):].split(':')[0]
            result.append((ref['run_id'], phase))
    return list(dict.fromkeys(result))


def terminal_receipt(native, run_id):
    if native.get('run_id') != run_id: return None
    status = native.get('status')
    if status == 'completed' and native.get('completed') is not True: return None
    if status not in {'completed', 'failed', 'cancelled', 'interrupted'}: return None
    usage = {k: v for k, v in (native.get('usage') or {}).items()
        if k in {'input_tokens', 'output_tokens', 'total_tokens'} and type(v) is int and v >= 0}
    return {'run_id': run_id, 'status': status, 'usage': usage}


def reconcile_interrupt(session_id, *, control=None, adapter=None):
    service = control or ControlRepository()
    data = service.repo.get(session_id)
    if not data: raise FileNotFoundError('工作会话不存在')
    with service.repo.psycopg.connect(service.repo.dsn) as conn:
        jobs = service.jobs(conn, data)
    for job in jobs:
        if job.get('status') != 'RECONCILING' or job.get('archived_by_session'): continue
        runs = pending_runs(job)
        if not runs: continue  # Admission/preprocessing still needs the worker's stop acknowledgement.
        if adapter is None:
            from services.api.settings import settings
            from services.agent_runtime import get_agent_runner
            adapter = get_agent_runner(settings.agent_engine, default_model=settings.deepseek_model_id)
        receipts = []
        for run_id, phase in runs:
            try:
                native = adapter.get_terminal(run_id)
            except Exception:
                native = None
            receipt = terminal_receipt(native, run_id) if isinstance(native, dict) else None
            if not receipt: break
            receipts.append(receipt)
        if len(receipts) != len(runs): continue
        current = service.repo.jobs.get_by_job_id(job['job_id'])
        if not current or current['version'] != job['version'] or current.get('archived_by_session'): continue
        if not current.get('control_interrupt'):
            from .reconciling_unlock import reconcile_non_interrupted_job
            reconcile_non_interrupted_job(service, session_id, current, receipts)
            continue
        if current.get('job_kind') == 'material_understanding':
            from services.material_understanding.repository import UnderstandingRepository
            UnderstandingRepository(service.repo.jobs).finish(current, 'CANCELLED', receipts=receipts)
            continue
        current.update(status='CANCELLED', stage='cancelled', interrupt_receipts=receipts)
        try: service.repo.jobs.replace(current, job['version'])
        except RuntimeError: pass
