"""Safe token and terminal metadata for native provider streams."""
import json
from tools.live_budget_database import columns as db_columns, tables as db_tables

if __package__:
    from tools.live_budget_upstream import safe_provider_token
else:
    from live_budget_upstream import safe_provider_token


def metadata_bytes(request_id=None, model=None, usage=None, error_type=None, error_code=None,
                  finish_reason=None, content_json_valid=None, terminal_event=None):
    return json.dumps({
        "terminal_event": terminal_event if terminal_event in {"response.completed","response.failed","response.incomplete"} else None,
        "provider_request_id": safe_provider_token(request_id),
        "provider_model": safe_provider_token(model),
        "provider_error_type": safe_provider_token(error_type),
        "provider_error_code": safe_provider_token(error_code),
        "finish_reason": safe_provider_token(finish_reason),
        "content_json_valid": content_json_valid if isinstance(content_json_valid, bool) else None,
        "usage": usage if isinstance(usage, dict) else {},
    }).encode()


def reported_usage(usage):
    keys = ("prompt_tokens", "completion_tokens", "total_tokens")
    return all(isinstance(usage.get(key), int) and not isinstance(usage.get(key), bool)
               and usage[key] >= 0 for key in keys)


def completed_provider_diagnostic(diagnostics):
    return diagnostics.get("stream_done") is True and diagnostics.get("content_json_valid") is True \
        and diagnostics.get("finish_reason") in {"stop", "tool_calls"}


def write_terminal_observation(db, reservation_id, terminal, *, evidence_source='provider_sse', evidence_hash=None):
    """Append execution evidence separately; never rewrite old usage or reservations."""
    from datetime import datetime, timezone
    import hashlib
    event = terminal.get('terminal_event')
    if event not in {'response.completed','response.failed','response.incomplete'}:
        return
    if evidence_source not in {'provider_sse','proxy_structured_log'}:
        raise ValueError('TERMINAL_EVIDENCE_SOURCE_INVALID')
    columns = db_columns(db, 'reservations')
    fields = 'name,task_ref,role,request_model' if {'task_ref','role','request_model'} <= columns else 'name,NULL,NULL,NULL'
    row = db.execute(f'SELECT {fields} FROM reservations WHERE id=%s', (reservation_id,)).fetchone()
    if not row: raise ValueError('TERMINAL_RESERVATION_MISSING')
    reason = terminal.get('finish_reason')
    if reason not in {'completed','failed','incomplete','max_output_tokens','content_filter'}: reason = None
    request_id = safe_provider_token(terminal.get('provider_request_id'))
    proof = {'reservation_id':reservation_id,'event':event,'reason':reason,'provider_request_id':request_id,
             'task_ref':row[1],'role':row[2],'model':row[3],'evidence_source':evidence_source}
    hashed = hashlib.sha256(json.dumps(proof,sort_keys=True).encode()).hexdigest()
    db.execute('SELECT id FROM reservations WHERE id=%s FOR UPDATE', (reservation_id,))
    prior = db.execute('SELECT event,reason FROM provider_terminal_observations WHERE reservation_id=%s',(reservation_id,)).fetchone()
    if prior and prior != (event,reason): raise ValueError('TERMINAL_OBSERVATION_CONFLICT')
    db.execute('INSERT INTO provider_terminal_observations VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',
        (reservation_id,event,reason,request_id,evidence_source,evidence_hash or hashed,datetime.now(timezone.utc).isoformat()))


def read_terminal_observation(db, reservation_id):
    tables = db_tables(db)
    if 'provider_terminal_observations' not in tables: return {}
    row = db.execute('SELECT event,reason,evidence_source FROM provider_terminal_observations WHERE reservation_id=%s',
                     (reservation_id,)).fetchone()
    if not row: return {}
    event, reason, source = row
    states = {'response.completed':'COMPLETED','response.failed':'FAILED','response.incomplete':'INCOMPLETE'}
    if event not in states or source not in {'provider_sse','proxy_structured_log'}:
        raise ValueError('TERMINAL_OBSERVATION_INVALID')
    return {'execution_status':states[event],'terminal_event':event,'terminal_reason':reason,
            'terminal_evidence_source':source}
