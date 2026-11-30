"""Explicit business closeout of a failed semantic run, leaving cost unknown."""
from datetime import datetime, timezone
import copy
import json

CODE = 'HERMES_SEMANTIC_SCHEMA_REJECTED_COST_UNKNOWN'
NATIVE_ERROR = 'HTTP 503: {"error":"strict_schema_unavailable"}'


def terminal_evidence(job, agent, bundle, *, force):
    if (not force or job.get('semantic_rebind') is not True or job.get('status') != 'RECONCILING'
            or job.get('output_mode') != 'structure_only' or job.get('max_calls') != 1
            or job.get('planned_calls') != 1 or not job.get('hermes_run_id')
            or job.get('usage') or job.get('usage_runs') or job.get('usage_status') != 'unknown'):
        return None
    if any(job.get(key) for key in ('semantic_proposal', 'semantic_rejected_proposal', 'output_structure',
                                    'output_draft_version', 'hermes_output_valid')):
        return None
    feedback = job.get('feedback') or {}
    if feedback.get('received_chars', 0) != 0:
        return None
    request = agent._request(job, bundle)
    if (request.role != 'template_semantic_rebind' or request.max_iterations != 1
            or request.task_ref != f"workbench-structure-{job['job_id']}"):
        return None
    run_id = job['hermes_run_id']
    if job.get('run_ids') != [run_id]:
        return None
    state = agent.adapter.get_terminal(run_id)
    if not isinstance(state, dict):
        return None
    if (not isinstance(state, dict) or state.get('run_id') != run_id or state.get('status') != 'failed'
            or state.get('model') != request.model_id or state.get('completed') is not False
            or state.get('partial') is not False or state.get('interrupted') is not False
            or state.get('error') != NATIVE_ERROR or state.get('usage') is not None):
        return None
    if any(state.get(key) for key in ('output', 'result', 'final', 'final_response', 'messages', 'payload')):
        return None
    return {'source': 'hermes_native_get', 'path': f'/v1/runs/{run_id}', 'run_id': run_id,
            'model': request.model_id, 'task_ref': request.task_ref, 'role': request.role,
            'status': 'failed', 'error': NATIVE_ERROR, 'completed': False, 'partial': False,
            'checked_at': datetime.now(timezone.utc).isoformat(), 'cost_known': False}


def closeout_snapshot(job, session_version, state, source_revision, bundle, evidence):
    """Validate frozen authority under repository locks, then form a CAS candidate."""
    from .native_template_workflow import freeze_native
    if (job.get('status') != 'RECONCILING' or job.get('semantic_rebind') is not True
            or job.get('hermes_run_id') != evidence['run_id']
            or session_version != job.get('workbench_session_version')
            or (state.get('task') or {}).get('id') != job['job_id']
            or source_revision != job.get('source_revision')
            or freeze_native(state['native_template'], state['structure'], bundle) != job.get('semantic_frozen')):
        return None
    updated = copy.deepcopy(job)
    updated.update(status='FAILED', stage='failed', business_terminal_code=CODE,
                   cost_reconciliation='pending_unknown', native_terminal_evidence=evidence,
                   reconcile_auto_poll=False, next_reconcile_at=None,
                   version=job['version'] + 1, updated_at=evidence['checked_at'])
    return updated


def closeout_semantic_failure(job, jobs, bundle, agent, *, force):
    """No retry, output adoption, cost claim, or session-version mutation."""
    try:
        evidence = terminal_evidence(job, agent, bundle, force=force)
        if evidence is None:
            return None
        with jobs.psycopg.connect(jobs.dsn) as conn, conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',
                         ('workbench:' + job['workbench_session_id'],))
            session = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                                   (job['workbench_session_id'],)).fetchone()
            source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
                                  'WHERE template_id=%s FOR UPDATE', (job['template_id'],)).fetchone()
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                               (job['job_id'],)).fetchone()
            if not row or not session or not source or row[0] != job:
                return None
            updated = closeout_snapshot(row[0], session[0], session[1], source[0], source[1], evidence)
            if updated is None:
                return None
            cursor = conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s '
                                  "AND (snapshot->>'version')::int=%s",
                                  (json.dumps(updated), job['exam_id'], job['version']))
            return updated if cursor.rowcount == 1 else None
    except Exception:
        return None
