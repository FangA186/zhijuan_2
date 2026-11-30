"""Read-only proof for an explicit new attempt; never settle the previous cost."""
from datetime import datetime, timezone
import re


def retry_candidate(job, session_id):
    run_id = job.get('hermes_run_id')
    return (job.get('job_kind') == 'template_parse' and job.get('output_mode') == 'structure_only'
        and job.get('semantic_rebind') is True and job.get('status') == 'RECONCILING'
        and job.get('workbench_session_id') == session_id and job.get('max_calls') == 1
        and job.get('planned_calls') == 1 and not job.get('stop_requested')
        and not job.get('superseded_by') and isinstance(run_id, str)
        and re.fullmatch(r'run_[A-Za-z0-9_-]{8,96}', run_id) is not None
        and job.get('run_ids') == [run_id])


def native_failure_evidence(job, session_id, bundle, agent):
    if not retry_candidate(job, session_id):
        raise ValueError('仅当前单次语义校正待核对任务可显式重新尝试')
    if any(job.get(key) for key in ('usage', 'usage_runs', 'semantic_proposal', 'semantic_rejected_proposal',
                                   'output_structure', 'output_draft_version', 'hermes_output_valid')):
        raise ValueError('旧任务已有费用或输出线索，不能放弃后重新调用')
    if (job.get('feedback') or {}).get('received_chars', 0) != 0:
        raise ValueError('旧任务已有输出进度，不能作为无输出失败重新调用')
    request = agent._request(job, bundle)
    if (request.role != 'template_semantic_rebind' or request.max_iterations != 1
            or request.task_ref != f"workbench-structure-{job['job_id']}"):
        raise ValueError('旧任务角色或调用绑定不匹配')
    run_id = job['hermes_run_id']
    state = agent.adapter.get_terminal(run_id, timeout=2.0)
    if not isinstance(state, dict):
        raise ValueError('旧任务原生状态尚不可确认')
    if (not isinstance(state, dict) or state.get('run_id') != run_id or state.get('status') != 'failed'
            or state.get('model') != request.model_id or state.get('completed') is not False
            or state.get('partial') is not False or state.get('interrupted') is not False
            or state.get('usage') is not None):
        raise ValueError('旧任务必须已明确失败且无部分结果或用量，不能重试未决运行')
    if any(state.get(key) for key in ('output', 'result', 'final', 'final_response', 'messages', 'payload')):
        raise ValueError('旧任务存在输出，不能放弃后重新调用')
    return {'source': 'hermes_native_get', 'method': 'GET', 'path': f'/v1/runs/{run_id}',
        'run_id': run_id, 'task_ref': request.task_ref, 'role': request.role, 'model': request.model_id,
        'native_status': 'failed', 'completed': False, 'partial': False, 'interrupted': False, 'usage_absent': True,
        'output_absent': True, 'session_id': session_id, 'session_version': job['workbench_session_version'],
        'source_revision': job['source_revision'], 'semantic_frozen': job['semantic_frozen'],
        'checked_at': datetime.now(timezone.utc).isoformat(), 'cost_known': False}


def abandoned_semantic_job(job, jobs):
    """Only a server-audited reciprocal retry edge exempts an old business job."""
    evidence = job.get('semantic_abandonment_evidence') or {}
    successor = next((item for item in jobs if item.get('job_id') == job.get('superseded_by')), None)
    if (not successor or job.get('status') != 'RECONCILING' or job.get('semantic_rebind') is not True
            or job.get('stop_requested') is not True or job.get('cost_reconciliation') != 'pending_unknown'
            or successor.get('supersedes_job_id') != job.get('job_id')
            or successor.get('semantic_rebind') is not True
            or successor.get('workbench_session_id') != job.get('workbench_session_id')
            or successor.get('template_id') != job.get('template_id')):
        return False
    authorization = successor.get('semantic_retry_authorization') or {}
    if (authorization.get('authorize_new_call') is not True
            or authorization.get('previous_job_id') != job.get('job_id')
            or authorization.get('model_id') != evidence.get('model')
            or authorization.get('session_version') != job.get('workbench_session_version')):
        return False
    expected = {'source': 'hermes_native_get', 'method': 'GET', 'run_id': job.get('hermes_run_id'),
        'path': f"/v1/runs/{job.get('hermes_run_id')}", 'role': 'template_semantic_rebind',
        'task_ref': f"workbench-structure-{job.get('job_id')}",
        'native_status': 'failed', 'completed': False, 'partial': False, 'interrupted': False, 'usage_absent': True,
        'output_absent': True, 'session_id': job.get('workbench_session_id'),
        'session_version': job.get('workbench_session_version'), 'source_revision': job.get('source_revision'),
        'semantic_frozen': job.get('semantic_frozen'), 'cost_known': False}
    return (all(evidence.get(key) == value for key, value in expected.items())
            and isinstance(evidence.get('model'), str) and bool(evidence['model'])
            and isinstance(evidence.get('checked_at'), str) and bool(evidence['checked_at'])
            and job.get('run_ids') == [job.get('hermes_run_id')]
            and job.get('max_calls') == 1 and job.get('planned_calls') == 1)


def blocking_semantic_jobs(jobs, *, except_job_id=None):
    return [job for job in jobs if job.get('status') in {'QUEUED', 'RUNNING', 'RECONCILING', 'UNKNOWN'}
            and job.get('job_id') != except_job_id and not abandoned_semantic_job(job, jobs)]
