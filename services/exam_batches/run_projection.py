"""Read projection for phase-2 batch runs, child item progress and available actions."""
from copy import deepcopy


def _item_actions(status: str, has_content: bool, confirmed: bool) -> list[str]:
    actions = []
    if has_content:
        actions.extend(['preview', 'edit_draft'])
    if status in {'FAILED', 'CANCELLED', 'PAUSED_BUDGET'}:
        actions.append('retry')
    if confirmed:
        actions.append('download')
    return actions


def project_batch_run(conn, run_row, item_rows: list) -> dict:
    (run_id, manifest_id, source_session_id, owner_id, mode, manifest_revision,
     confirmation_nonce, manifest_hash, status, frozen_manifest, _frozen_refs,
     shared_blueprint, blueprint_status, blueprint_job_id, blueprint_error,
     budget_limit, settled_tokens, reserved_tokens, cancel_requested,
     created_at, updated_at) = run_row

    child_ids = [r[5] for r in item_rows]
    content_revs = {}
    confirmed_set = set()
    if child_ids:
        for sid, crev in conn.execute(
            'SELECT session_id, content_revision FROM draft_first_sessions WHERE session_id = ANY(%s)',
            (child_ids,),
        ).fetchall():
            content_revs[sid] = crev or 0
        for (sid,) in conn.execute(
            "SELECT DISTINCT session_id FROM draft_first_confirmations WHERE session_id = ANY(%s) AND status='CONFIRMED'",
            (child_ids,),
        ).fetchall():
            confirmed_set.add(sid)

    items = []
    drafted_count = 0
    finalized_count = 0
    for rec in item_rows:
        (item_id, row_id, position, title, variant_label, child_sid,
         frozen_input, item_status, current_job_id, attempt_count,
         item_settled, item_reserved, last_error, item_updated) = rec
        crev = content_revs.get(child_sid, 0)
        has_content = crev > 0
        confirmed = child_sid in confirmed_set
        if has_content:
            drafted_count += 1
        if confirmed:
            finalized_count += 1
        items.append({
            'item_id': item_id,
            'row_id': row_id,
            'position': position,
            'title': title,
            'variant_label': variant_label,
            'child_session_id': child_sid,
            'scope_summary': (frozen_input or {}).get('scope_summary') or '',
            'status': item_status,
            'current_job_id': current_job_id,
            'attempt_count': attempt_count,
            'content_revision': crev,
            'has_content': has_content,
            'confirmed': confirmed,
            'settled_tokens': item_settled,
            'reserved_tokens': item_reserved,
            'last_error': last_error,
            'actions': _item_actions(item_status, has_content, confirmed),
            'updated_at': item_updated.isoformat(),
        })

    return {
        'run_id': run_id,
        'manifest_id': manifest_id,
        'source_session_id': source_session_id,
        'owner_id': owner_id,
        'mode': mode,
        'manifest_revision': manifest_revision,
        'confirmation_nonce': confirmation_nonce,
        'manifest_hash': manifest_hash,
        'status': status,
        'title': str(((frozen_manifest or {}).get('common_values') or {}).get('title') or '多卷批次'),
        'blueprint': {
            'status': blueprint_status,
            'job_id': blueprint_job_id,
            'error': blueprint_error,
            'frozen': bool(shared_blueprint),
            'blueprint_hash': (shared_blueprint or {}).get('blueprint_hash') if isinstance(shared_blueprint, dict) else None,
        },
        'budget': {
            'limit_tokens': budget_limit,
            'settled_tokens': settled_tokens,
            'reserved_tokens': reserved_tokens,
            'remaining_tokens': max(0, budget_limit - settled_tokens - reserved_tokens),
        },
        'counts': {
            'total': len(items),
            'drafted': drafted_count,
            'finalized': finalized_count,
            'completed': sum(1 for i in items if i['status'] == 'COMPLETED'),
            'failed': sum(1 for i in items if i['status'] == 'FAILED'),
            'reconciling': sum(1 for i in items if i['status'] == 'RECONCILING'),
        },
        'cancel_requested': cancel_requested,
        'can_cancel_remaining': any(i['status'] in {'PENDING', 'PAUSED_BUDGET'} for i in items) and not cancel_requested,
        'items': items,
        'created_at': created_at.isoformat(),
        'updated_at': updated_at.isoformat(),
    }
