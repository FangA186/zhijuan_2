"""Explicit resume attempts keep previous provider runs as immutable audit records."""


def attempt_suffix(slot):
    attempt = slot.get('resume_attempt', 0)
    return f':resume:{attempt}' if attempt else ''


def generation_ref(job_id, slot):
    return f"{job_id}:{slot['slot_id']}" + attempt_suffix(slot)


def run_record_key(slot, phase, repair_attempt=0):
    return phase + attempt_suffix(slot) + (f':repair:{repair_attempt}' if repair_attempt else '')


def prepare_resume(job):
    for slot in job.get('slots', []):
        if slot.get('status') in {'READY', 'REVIEW_REQUIRED'}:
            continue
        slot['resume_attempt'] = slot.get('resume_attempt', 0) + 1
        slot['status'], slot['failure'] = 'PENDING', None
        slot.pop('repair_attempt', None)
    job['error'], job['error_code'] = None, None
