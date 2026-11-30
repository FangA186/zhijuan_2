"""Transaction-local fences for explicitly recovering an already completed student run."""
from .job_attempts import generation_ref, run_record_key
from services.exam.generation_mode import validate_job_mode


def assert_completed_student_run(job, slot_id, run_id):
    if job.get('status') not in {'RECONCILING', 'PAUSED', 'PARTIAL_FAILED'} or validate_job_mode(job) != 'student_only':
        raise RuntimeError('Recovery requires a reconciling student-only job')
    slot = next((s for s in job['slots'] if s['slot_id'] == slot_id), None)
    recoverable_failure = bool(slot and slot.get('status') == 'FAIL'
        and (slot.get('failure') or {}).get('phase') == 'author'
        and (slot.get('failure') or {}).get('code') == 'GENERATION_ERROR')
    if not slot or (slot.get('status') != 'AUTHORING' and not recoverable_failure):
        raise RuntimeError('Recovery slot is not authoring')
    if job['status']=='PARTIAL_FAILED' and not recoverable_failure:
        raise RuntimeError('Partial failure recovery requires a settled author failure')
    if job['status']=='PARTIAL_FAILED' and any(s.get('status') not in {'READY','REVIEW_REQUIRED','FAIL'} for s in job['slots']):
        raise RuntimeError('Partial failure recovery cannot change an active or unknown slot')
    records = job.get('run_refs', {}).get(slot_id, {})
    matches = [(attempt, records.get(run_record_key(slot, 'author', attempt), {}))
               for attempt in range(slot.get('repair_attempt', 0) + 1)
               if records.get(run_record_key(slot, 'author', attempt), {}).get('run_id') == run_id]
    if len(matches) != 1: raise RuntimeError('Recovery run identity is ambiguous')
    attempt, record = matches[0]
    expected_ref = generation_ref(job['job_id'], slot) + ':author' + (f':repair:{attempt}' if attempt else '')
    if (record.get('state') not in {'completed','candidate_checkpoint'} or record.get('native_status') != 'completed'
            or record.get('native_completed') is not True or record.get('partial') is not False
            or record.get('task_ref') != expected_ref):
        raise RuntimeError('Recovery requires the original persisted completed author run')
    return slot


def assert_recovery_snapshot(conn, job, slot_id, run_id, candidate, validation):
    slot = assert_completed_student_run(job, slot_id, run_id)
    if (validation.get('generation_mode') != 'student_only' or validation.get('overall_status') == 'FAIL'
            or any(check.get('status') == 'FAIL' for check in validation.get('rule_checks', []))
            or validation.get('revision') != {'spec_revision': job['spec_revision'],
                'plan_revision': job['revision'], 'question_revision_id': generation_ref(job['job_id'], slot)}):
        raise RuntimeError('Recovery validation failed or revision changed')
    from services.agent_runtime.validation.schema_validator import validate_student_candidate
    validate_student_candidate(candidate)
    draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE',
                         (job['exam_id'],)).fetchone()
    expected = job.get('plan_snapshot') or {}
    if (not draft or draft[0].get('spec_revision') != job['spec_revision']
            or draft[0].get('spec') != job['spec_snapshot']
            or draft[0].get('blueprint') != expected):
        raise RuntimeError('Recovery specification or frozen blueprint changed')
    if conn.execute('SELECT 1 FROM generation_job_results WHERE job_id=%s AND slot_id=%s',
                    (job['job_id'], slot_id)).fetchone():
        raise RuntimeError('Recovery cannot overwrite an existing result')
    if (job.get('reference_layout_snapshot') or {}).get('mode') != 'native':
        raise RuntimeError('Recovery requires a frozen native template')
    session = conn.execute('SELECT exam_id,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                           (job.get('workbench_session_id'),)).fetchone()
    if not session or session[0] != job['exam_id']:
        raise RuntimeError('Recovery workbench session changed')
    from .job_native_admission import assert_native_job_snapshot
    assert_native_job_snapshot(conn, job, session[1])
