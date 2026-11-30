"""A completed initial-binding task may precede reuse of its unchanged original plan."""
from .plan_resume_guard import digest


def completed_bootstrap_task(conn, session, draft, source):
    task_id = (session['state'].get('task') or {}).get('id')
    row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                       (task_id,)).fetchone()
    if not row:
        return False
    job = row[0]
    state = session['state']
    return bool(job.get('native_bootstrap') is True and job.get('status') == 'COMPLETED'
        and job.get('workbench_session_id') == session['session_id']
        and job.get('template_id') == (state.get('structure') or {}).get('template_id')
        and job.get('source_revision') == source[0]
        and job.get('native_source_bundle_hash') == digest(source[1])
        and job.get('native_frozen_structure') == state.get('structure')
        and job.get('native_frozen_draft') == draft
        and job.get('frozen_spec_revision') == draft.get('spec_revision')
        and job.get('frozen_plan_hash') == (draft.get('blueprint') or {}).get('plan_hash')
        and state.get('native_template')
        and job.get('native_record_sha256') == digest(state['native_template']))
