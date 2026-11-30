"""Derived per-child input construction with strict sibling-row isolation."""
from copy import deepcopy
import json
from services.material_understanding.sources import epoch as mu_epoch
from services.requirements.catalogue import digest
from .frozen_materials import capture_frozen_material_refs, read_frozen_reference_docx

__all__ = ['build_derived_child_input', 'capture_frozen_material_refs', 'read_frozen_reference_docx']


def build_derived_child_input(
    source_session: dict,
    row: dict,
    common_values: dict,
    frozen_refs: dict,
    *,
    mode: str,
    run_id: str,
    shared_blueprint: dict | None = None,
) -> dict:
    """Build isolated per-child input that strips sibling-row instructions and pins scope."""
    state = source_session.get('state') or {}
    parent_sel = state.get('curriculum_selection')
    row_derived = row.get('derived_selection')
    child_sel = deepcopy(row_derived) if isinstance(row_derived, dict) else deepcopy(parent_sel)
    effective = {**deepcopy(common_values), **deepcopy(row.get('overrides') or {}), 'title': row['title']}
    if child_sel:
        effective['curriculum_selection_hash'] = child_sel['selection_hash']
        effective['taught_scope'] = {'topics': list(child_sel.get('allowed_leaf_ids') or [])}
        if child_sel.get('textbooks'):
            effective['material_id'] = child_sel['textbooks'][0]['material_id']
    common_req = str(common_values.get('content_requirements') or '').strip()
    row_req = str((row.get('overrides') or {}).get('row_requirements') or '').strip()
    effective_requirements = '\n'.join(part for part in (common_req, row_req) if part)
    if effective_requirements:
        effective['content_requirements'] = effective_requirements
    else:
        effective.pop('content_requirements', None)
    effective.pop('row_requirements', None)

    structure = deepcopy(state.get('structure')) or {
        'template_id': frozen_refs.get('template_id'),
        'header': {}, 'layout': {}, 'sections': [], 'unresolved': [], 'structure_deferred': True,
    }
    if frozen_refs.get('frozen_docx_ref'):
        structure['frozen_docx_ref'] = deepcopy(frozen_refs['frozen_docx_ref'])

    sources = []
    if child_sel:
        sources.append({
            'id': 'derived:curriculum',
            'kind': 'curriculum_selection',
            'text': json.dumps({
                'textbooks': child_sel.get('textbooks') or [],
                'allowed_leaf_ids': child_sel.get('allowed_leaf_ids') or [],
                'scope_summary': row.get('scope_summary') or '',
            }, ensure_ascii=False),
        })
    if effective_requirements:
        sources.append({
            'id': f'derived:requirements:{row["row_id"]}',
            'kind': 'derived_requirements',
            'text': effective_requirements,
        })
    if shared_blueprint is not None:
        sources.append({
            'id': f'derived:blueprint:{run_id}',
            'kind': 'shared_blueprint',
            'text': json.dumps({'variant_label': row.get('variant_label'), 'blueprint': shared_blueprint}, ensure_ascii=False),
        })

    parent_mu = state.get('material_understanding') or {}
    child_state = {
        'workflow_mode': 'draft_first_v1',
        'curriculum_selection': child_sel,
        'curriculum_selection_initialized': bool(child_sel),
        'material_reference_id': frozen_refs.get('template_id'),
        'answer_sheet_template': deepcopy(frozen_refs.get('answer_sheet_template')),
        **({'structure': deepcopy(state['structure'])} if state.get('structure') else {}),
        'display_title': row['title'],
        'batch_origin': {
            'run_id': run_id, 'source_session_id': source_session['session_id'],
            'row_id': row['row_id'], 'mode': mode, 'variant_label': row.get('variant_label'),
            'parent_mu_id': parent_mu.get('id'), 'parent_mu_epoch': parent_mu.get('input_epoch'),
            'frozen_material_digest': frozen_refs.get('snapshot_digest'),
        },
        'draft_first': {'status': 'EMPTY', 'content_revision': 0, 'scoring_revision': 0},
    }
    child_mu_values = deepcopy(effective)
    if isinstance(child_mu_values.get('region'), dict):
        from services.regions.catalog import get_region
        try:
            reg = get_region(child_mu_values['region'].get('province_code'), child_mu_values['region'].get('city_code'))
            child_mu_values['region'] = reg['province_name'] + reg['city_name']
        except ValueError:
            pass
    child_bundle = {'session_id': '', 'state': child_state, 'files': [], 'messages': []}
    child_state['material_understanding'] = {
        'id': f'derived:{run_id}:{row["row_id"]}',
        'status': 'COMPLETED' if parent_mu.get('status') in {'COMPLETED', 'PARTIAL'} else 'MANUAL_OVERRIDE',
        'ignored_file_ids': list(parent_mu.get('ignored_file_ids') or []),
        'values': child_mu_values,
        'field_issues': [], 'source_status': [], 'error': None,
        'input_epoch': mu_epoch(child_bundle),
    }
    frozen_input = {
        'run_id': run_id, 'row_id': row['row_id'], 'mode': mode, 'variant_label': row.get('variant_label'),
        'values': effective, 'curriculum_selection': child_sel,
        'scope_summary': row.get('scope_summary') or '',
        'effective_requirements': effective_requirements,
        'structure': structure, 'frozen_material_refs': deepcopy(frozen_refs),
        'shared_blueprint': deepcopy(shared_blueprint),
        'sources': sources, 'source_state': {},
        'derived_fingerprint': digest([run_id, row['row_id'], effective, child_sel, frozen_refs, shared_blueprint]),
    }
    return {'child_state': child_state, 'frozen_input': frozen_input}
