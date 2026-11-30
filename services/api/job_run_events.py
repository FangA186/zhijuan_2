"""Pure snapshot updates, executed under the repository's transaction/version fence."""
import copy
import json
from datetime import datetime, timezone

from services.agent_runtime.validation.text import safe_text

MAX_REPAIRS = 2
MAX_ACTIVITY_CHARS = 1_000_000


def append_activity(job, slot_id, phase, attempt, data, run_id=None):
    activity = job.setdefault('activity', [])
    kind = data.get('event', 'status')
    # Explicit wire fields only. Never persist private reasoning or arbitrary envelope data.
    fields = {k: safe_text(v) if isinstance(v, str) else v for k, v in data.items()
              if k in {'event', 'delta', 'text', 'output', 'error', 'status', 'tool', 'duration'}
              and isinstance(v, (str, int, float, bool))}
    message = fields.get('delta') or fields.get('output') or fields.get('text') or fields.get('error') or fields.get('status') or kind
    tail = activity[-1] if activity else {}
    if kind == 'message.delta' and all(tail.get(k) == v for k, v in
            [('kind', kind), ('slot_id', slot_id), ('role', phase), ('attempt', attempt)]):
        tail['message'] += message
        tail['data']['delta'] += message
        tail['timestamp'] = datetime.now(timezone.utc).isoformat()
    else:
        job['activity_seq'] = job.get('activity_seq', 0) + 1
        activity.append({'id': job['activity_seq'], 'timestamp': datetime.now(timezone.utc).isoformat(),
                         'role': phase, 'slot_id': slot_id, 'attempt': attempt, 'run_id': run_id,
                         'kind': kind, 'level': 'error' if fields.get('error') else 'info',
                         'message': message, 'data': fields})
    # ponytail: snapshot tail capped at 1M chars; move to an event table for longer runs.
    while activity and (sum(len(x['message']) for x in activity) > MAX_ACTIVITY_CHARS or len(activity) > 2000):
        activity.pop(0)
        job['activity_dropped'] = job.get('activity_dropped', 0) + 1


def apply_run_event(job, slot, event):
    from .job_attempts import generation_ref, run_record_key
    phase, kind = event.get('phase'), event.get('event')
    attempt = event.get('attempt', 0)
    if phase not in {'author', 'solver', 'reviewer', 'listening_material'} or type(attempt) is not int or not 0 <= attempt <= MAX_REPAIRS:
        raise ValueError('Unsupported run phase or repair attempt')
    allowed = {'phase_started', 'hermes_run_admitted', 'completed', 'activity', 'repair_reserved', 'candidate_checkpoint'}
    if kind not in allowed:
        raise ValueError('Unsupported run event')
    ref = f"{generation_ref(job['job_id'], slot)}:{phase}" + (f':repair:{attempt}' if attempt else '')
    if event.get('task_ref') != ref:
        raise ValueError('Unexpected task reference')
    reserved = slot.get('repair_attempt', 0)
    if kind == 'repair_reserved':
        if phase != 'author' or attempt != reserved + 1:
            raise ValueError('Repair quota or sequence violated')
        slot['repair_attempt'] = attempt
    elif attempt != reserved:
        raise ValueError('Unreserved or stale repair attempt')
    key = run_record_key(slot, phase, attempt)
    existing = job.get('run_refs', {}).get(slot['slot_id'], {}).get(key, {})
    if kind == 'completed' and (not existing.get('run_id')
            or event.get('run_id') != existing['run_id']):
        raise ValueError('Terminal receipt does not match the admitted Hermes run')
    record = job.setdefault('run_refs', {}).setdefault(slot['slot_id'], {}).setdefault(key, {})
    if kind == 'phase_started' and record.get('state') not in {None, 'repair_reserved'}:
        raise ValueError('Run already started; reconcile instead of readmitting')
    record.update(task_ref=ref)
    if kind != 'activity' or record.get('state') not in {'completed','candidate_checkpoint'}:
        record['state'] = kind
    if kind == 'hermes_run_admitted':
        run_id = event.get('run_id')
        if not run_id or record.get('run_id') not in (None, run_id):
            raise ValueError('Missing or conflicting Hermes run id')
        record['run_id'] = run_id
        deadline = event.get('deadline_utc')
        if isinstance(deadline, str) and deadline:
            parsed = datetime.fromisoformat(deadline.replace('Z', '+00:00'))
            if parsed.tzinfo is None: raise ValueError('Run deadline must include timezone')
            record['deadline_utc'] = parsed.isoformat()
    if kind == 'completed':
        # This is a terminal Hermes run receipt; candidate/slot success is committed elsewhere.
        for field in ('native_status', 'native_completed', 'partial', 'output_valid'):
            record.pop(field, None)
        if event.get('native_status') == 'completed':
            record['native_status'] = 'completed'
        for field in ('native_completed', 'partial', 'output_valid'):
            if type(event.get(field)) is bool:
                record[field] = event[field]
        record['usage'] = {k: v for k, v in event.get('usage', {}).items()
                           if k in {'input_tokens', 'output_tokens', 'total_tokens',
                                    'cache_read_tokens', 'cache_write_tokens'}
                           and type(v) is int and v >= 0}
        records = [r for phases in job['run_refs'].values() for r in phases.values()]
        job['tokens_used_known'] = sum(r.get('usage', {}).get('total_tokens', 0) for r in records)
        job['tokens_used'] = None  # Future repairs/calls remain unknown until the job settles.
        job['usage_status'] = 'PARTIAL_UNKNOWN'
    if kind == 'candidate_checkpoint':
        record['checkpoint'] = copy.deepcopy(event['checkpoint'])
    if kind == 'activity':
        append_activity(job, slot['slot_id'], phase, attempt, event.get('data', {}), record.get('run_id'))
    elif kind != 'candidate_checkpoint':
        append_activity(job, slot['slot_id'], phase, attempt, {'event': kind}, record.get('run_id'))


def settled_token_total(job):
    """Return a final token total only when every persisted run has a complete usage receipt."""
    if job.get('status') not in {'COMPLETED', 'PARTIAL_FAILED', 'FAILED', 'CANCELLED'}:
        return None
    refs = job.get('run_refs')
    if not isinstance(refs, dict) or not refs:
        return None
    totals = []
    seen_run_ids = set()
    required = ('input_tokens', 'output_tokens', 'total_tokens')
    for phases in refs.values():
        if not isinstance(phases, dict) or not phases:
            return None
        for record in phases.values():
            if not isinstance(record, dict):
                return None
            run_id = record.get('run_id')
            terminal = (record.get('native_status') == 'completed'
                        and record.get('native_completed') is True and record.get('partial') is False)
            if not isinstance(run_id, str) or not run_id.startswith('run_') or not terminal:
                return None
            if run_id in seen_run_ids:
                return None
            seen_run_ids.add(run_id)
            usage = record.get('usage')
            if not isinstance(usage, dict) or any(type(usage.get(key)) is not int or usage[key] < 0
                                                  for key in required):
                return None
            if usage['total_tokens'] != usage['input_tokens'] + usage['output_tokens']:
                return None
            totals.append(usage['total_tokens'])
    if not totals:
        return None
    total = sum(totals)
    known = job.get('tokens_used_known')
    if known is not None and (type(known) is not int or known != total):
        return None
    return total
