"""Public progress facts only; never expose candidate text or model reasoning."""
from datetime import datetime, timezone


def progress(job):
    sources = len(job.get('input', {}).get('sources', []))
    completed = len(job.get('chunks', []))
    request = job.get('active_request') or {}
    role = request.get('role')
    phase = ('reviewing' if role == 'requirements_reviewer' else
             'repairing' if role == 'planner_repair' else
             'reading' if request.get('payload', {}).get('phase') == 'extract_requirement_chunk'
             else 'merging')
    return {'repair_attempts': sum(a.get('role') == 'planner_repair' for a in job.get('attempts', [])),
            'phase': phase, 'completed_blocks': completed,
            'total_blocks': sources if sources > 1 else 0,
            'created_at': job.get('created_at'), 'updated_at': job.get('updated_at'),
            'observed_at': datetime.now(timezone.utc).isoformat()}
