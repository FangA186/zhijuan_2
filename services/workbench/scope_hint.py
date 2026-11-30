"""Source-bound AI scope suggestions with recorded outcomes; no log scraping or regex."""
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from .scope_prefill_contract import collect, epoch, validate


def _save(repo, session, record):
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:'+session['session_id'],))
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                           (session['session_id'],)).fetchone()
        if not row or row[0]!=session['version']: return False
        state = dict(row[1])
        old = state.get('scope_prefill')
        if old and old.get('task_ref')!=record['task_ref']:
            state.setdefault('scope_prefill_history', []).append(old)
        state['scope_prefill'] = record
        state.pop('image_scope_hint', None)
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s',
                     (json.dumps(state, ensure_ascii=False), session['session_id']))
    return True


def _publish(repo, sid, record):
    current = repo.get(sid)
    if not current or (current['state'].get('scope_prefill') or {}).get('task_ref')!=record['task_ref']: return
    try: unchanged = epoch(current)==record['epoch']
    except Exception: unchanged = False
    if not unchanged: record = {**record, 'status':'STALE', 'result':None}
    _save(repo, current, record)


def run_full_scope(session_id, *, background=False):
    from services.workbench.repository import WorkbenchRepository
    from services.api.settings import settings
    from services.agent_runtime import AgentRequest, get_agent_runner
    repo = WorkbenchRepository(); session = repo.get(session_id)
    if not session: return
    if session['state'].get('curriculum_selection'): return  # Explicit checkbox scope needs no separate paid scope inference.
    from services.requirements.input import session_epoch
    record = {'task_ref':'scope-prefill-'+str(uuid4()), 'status':'RUNNING',
              'session_epoch':session_epoch(session), 'created_at':datetime.now(timezone.utc).isoformat()}
    prior = session['state'].get('scope_prefill') or {}
    if prior.get('session_epoch')==record['session_epoch']:
        if prior.get('status') in {'RUNNING','RECONCILING'}: return
        if prior.get('status') in {'READY','NEEDS_REVIEW','NO_SCOPE'} and prior.get('epoch')==epoch(session): return
    if not _save(repo, session, record): return
    if background:
        import threading
        threading.Thread(target=_run_claimed, args=(repo, session_id, record), daemon=True).start()
        return
    return _run_claimed(repo, session_id, record)


def _run_claimed(repo, session_id, record):
    from services.api.settings import settings
    from services.agent_runtime import AgentRequest, get_agent_runner
    try:
        frozen = repo.get(session_id)
        record['epoch'] = epoch(frozen)
        context, images = collect(frozen)
        if epoch(repo.get(session_id))!=record['epoch']: raise ValueError('SCOPE_INPUT_CHANGED')
        record['input'] = context
        if not _save(repo, frozen, record): return
        request = AgentRequest(task_ref=record['task_ref'], provider='deepseek-official',
            model_id=settings.deepseek_model_id, role='scope_prefill', input_payload=context,
            schema_name='scope-prefill-v1', skill_bundle_hash='', policy_hash='', max_iterations=1,
            deadline_utc=(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat(),
            capability_grant_ref='isolated-requirements-no-tools', vision_inputs=images)
        def cancelled():
            current = repo.get(session_id)
            return not current or (current['state'].get('scope_prefill') or {}).get('task_ref')!=record['task_ref'] or epoch(current)!=record['epoch']
        result = get_agent_runner(settings.agent_engine, default_model=settings.deepseek_model_id).run_stage(
            request, lambda event: None, cancelled)
        record['usage'] = dict(result.usage); record['run_status'] = result.status
        if result.status in {'UNKNOWN','TIMED_OUT'}:
            record.update(status='RECONCILING', error='SCOPE_RUN_UNKNOWN')
        elif result.status!='SUCCEEDED':
            record.update(status='FAILED', error='SCOPE_MODEL_FAILED')
        else:
            value = validate(result.payload, context)
            record.update(status=value['status'], result=value)
    except Exception as exc:
        record.update(status='FAILED', error=type(exc).__name__)
    record['finished_at'] = datetime.now(timezone.utc).isoformat()
    if 'epoch' in record: _publish(repo, session_id, record)
    else:
        current = repo.get(session_id)
        if current and (current['state'].get('scope_prefill') or {}).get('task_ref')==record['task_ref']:
            _save(repo, current, record)


def start_full_scope(session_id):
    run_full_scope(session_id, background=True)
