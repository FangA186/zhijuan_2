"""Read projection and staleness calculation for persisted batch manifests."""
from copy import deepcopy
from services.draft_first.setup_state import database_epoch
from services.requirements.source_state import assert_source_state
from services.workbench.repository import WorkbenchConflict
from .prefill import build_prefill_suggestion


def summarize_derived_selection(derived: dict | None, fallback_summary: str = '') -> str:
    if not isinstance(derived, dict):
        return fallback_summary
    books = derived.get('textbooks') or []
    if not books:
        return fallback_summary
    titles = [str(u.get('title') or '').strip() for u in books[0].get('selected_units') or [] if u.get('title')]
    return '、'.join(titles) or fallback_summary


def project_manifest_response(conn, sid: str, session_version: int, state: dict,
                              manifest_row, row_records: list, session: dict) -> dict:
    if not manifest_row or manifest_row[3] != 'ACTIVE':
        return {
            'session_id': sid,
            'session_version': session_version,
            'enabled': False,
            'manifest': None,
            'prefill_suggestion': build_prefill_suggestion(session),
        }
    (manifest_id, owner_id, mode, _status, manifest_revision, common_values,
     source_epoch, source_state, _sel_hash, _tpl_ref, _prefill, manifest_hash, updated_at) = manifest_row
    current_epoch = database_epoch(conn, sid, state, common_values)
    stale = source_epoch != current_epoch
    stale_reason = '教材、要求或附件已变化，请核对后重新保存多卷清单' if stale else None
    if not stale:
        try:
            assert_source_state(conn, {'source_state': source_state or {}})
        except WorkbenchConflict as exc:
            stale = True
            stale_reason = str(exc)
    parent_summary = ''
    parent_sel = state.get('curriculum_selection')
    if isinstance(parent_sel, dict) and parent_sel.get('textbooks'):
        parent_summary = '、'.join(
            str(u.get('title') or '').strip()
            for u in parent_sel['textbooks'][0].get('selected_units') or [] if u.get('title')
        )
    projected_rows, blocking_count = [], 0
    for rec in row_records:
        row_id, position, title, variant_label, scope_ids, derived, overrides, issues = rec[:8]
        group_id = rec[8] if len(rec) > 8 else None
        group_mode = rec[9] if len(rec) > 9 else None
        issues = list(issues or [])
        blocking_count += sum(1 for item in issues if item.get('severity', 'blocking') == 'blocking')
        effective = {**deepcopy(common_values), **deepcopy(overrides or {})}
        effective['title'] = title
        fallback_summary = parent_summary or '沿用公共教材范围' if mode == 'parallel_ab' else ''
        projected_rows.append({
            'row_id': row_id,
            'group_id': group_id,
            'group_mode': group_mode,
            'position': position,
            'title': title,
            'variant_label': variant_label,
            'scope_node_ids': list(scope_ids or []),
            'scope_summary': summarize_derived_selection(derived, fallback_summary),
            'derived_selection_hash': (derived or {}).get('selection_hash') if isinstance(derived, dict) else None,
            'overrides': deepcopy(overrides or {}),
            'effective_values': effective,
            'validation_issues': issues,
        })
    return {
        'session_id': sid,
        'session_version': session_version,
        'enabled': True,
        'manifest': {
            'manifest_id': manifest_id,
            'owner_id': owner_id,
            'mode': mode,
            'manifest_revision': manifest_revision,
            'manifest_hash': manifest_hash,
            'stale': stale,
            'stale_reason': stale_reason,
            'ready_for_generation': (not stale) and blocking_count == 0,
            'blocking_issue_count': blocking_count,
            'common_values': deepcopy(common_values),
            'rows': projected_rows,
            'updated_at': updated_at.isoformat(),
        },
        'prefill_suggestion': None,
    }
