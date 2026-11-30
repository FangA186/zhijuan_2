"""New queued completions keep a 10-minute execution budget after they are claimed."""
from datetime import datetime,timedelta,timezone


def execution_window(job,now=None):
    if not job.get('queue_deadline_utc'):return {}
    now=now or datetime.now(timezone.utc)
    if (job.get('status')!='QUEUED' or job.get('started_at') or job.get('hermes_run_id')
            or job.get('usage') or job.get('max_calls')!=1):
        raise ValueError('TEMPLATE_COMPLETION_EXECUTION_ALREADY_STARTED')
    expires=datetime.fromisoformat(job['queue_deadline_utc'].replace('Z','+00:00'))
    created=datetime.fromisoformat(job['created_at'].replace('Z','+00:00'))
    if expires.tzinfo is None or created.tzinfo is None or not created<=now<expires or expires-created>timedelta(hours=24,seconds=1):
        raise ValueError('TEMPLATE_COMPLETION_QUEUE_EXPIRED')
    return {'original_deadline_utc':job['deadline_utc'],'deadline_utc':(now+timedelta(minutes=10)).isoformat()}
