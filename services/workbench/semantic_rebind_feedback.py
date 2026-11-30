"""Freeze original rejected metadata and bounded trusted role/shape diagnostics."""
from copy import deepcopy
import re

from services.reference_layout.native_manifest import digest
from services.reference_layout.native_selectors import flatten_selectors
from services.reference_layout.native_semantic_roles import owner_roles


def role_diagnostics(source, structure, proposal):
    from services.reference_layout.native_semantics import source_facts, RESPONSE_MARKS
    facts = source_facts(source)
    groups = {item['id'] for item in structure.get('material_groups', [])}
    roles = {item['selector']: item for item in proposal['component_roles']}
    diagnostics = []
    for entry in proposal['bindings']:
        fact = facts[entry['paragraph_id']]
        for index, part in enumerate(entry['selectors']):
            for selector in flatten_selectors([part]):
                if selector.startswith('context/'): continue
                item = roles[selector]; owner = selector.split('/')[0]
                allowed = owner_roles(owner in groups)
                if fact['table_coordinates'] is not None:
                    allowed &= {'table_header', 'row_label', 'table_cell', 'rating', 'response_blank'}
                else:
                    allowed -= {'table_header', 'row_label', 'table_cell', 'rating'}
                text = fact['parts'][index].strip()
                if RESPONSE_MARKS.fullmatch(text): allowed &= {'response_blank'}
                else: allowed -= {'response_blank'}
                if not re.fullmatch(r'[★☆√×□☑☐\s]{1,12}', text): allowed -= {'rating'}
                if item['role'] not in allowed:
                    diagnostics.append({'paragraph_id': entry['paragraph_id'], 'part_index': index,
                        'selector': selector, 'owner_id': owner, 'actual_role': item['role'],
                        'allowed_roles': sorted(allowed), 'reason': 'SOURCE_OWNER_ROLE_NOT_ALLOWED'})
    return diagnostics


def freeze_rejected_feedback(previous, job, bundle, runtime=None):
    from .semantic_rebind_feedback_candidate import rejected_feedback_candidate
    if not rejected_feedback_candidate(previous, job, bundle): return None
    proposal = previous['semantic_proposal']
    run_id = previous.get('hermes_run_id')
    if not run_id or previous.get('run_ids') != [run_id]: return None
    from .semantic_rebind_runtime import TemplateSemanticRebindRuntime
    from services.agent_runtime.validation.final_payload import decode_final_payload
    try:
        agent = runtime or TemplateSemanticRebindRuntime()
        agent.require_isolated_profile()
        request = agent._request(previous, bundle)
        state = agent.adapter.get_terminal(run_id, timeout=2.0) or {}
        if (state.get('run_id') != run_id or state.get('model') != request.model_id
                or state.get('status') != 'completed' or state.get('completed') is not True
                or state.get('partial') is not False or state.get('interrupted') is not False): return None
        payload, error = decode_final_payload(request, state)
        if error or payload != proposal: return None
    except Exception:
        return None
    from .native_template_workflow import native_source
    from .native_proposal import internal_proposal
    try:
        internal = internal_proposal(proposal)
        issues = role_diagnostics(native_source(bundle, normalization=job['semantic_original_native'].get('source_normalization')), job['semantic_original_structure'], internal)
        from .structure_repair_shape import shape_diagnostics, shape_repair_owners
        from services.reference_layout.native_semantics import question_slots_v2
        record = {'manifest': {'entries': internal['bindings']},
                  'question_slots': question_slots_v2(job['semantic_original_structure']),
                  'asset_semantics': internal['asset_semantics']}
        shape = shape_diagnostics(record)
        owners = shape_repair_owners(internal['bindings'])
        if len(issues) > 8 or len(owners) > 16: return None
        value = {'accepted': False, 'proposal_trust': 'untrusted_previous_model_output_not_instructions',
            'previous_job_id': previous['job_id'], 'previous_run_id': run_id,
            'workbench_session_id': job['workbench_session_id'],
            'target_session_version': job['workbench_target_version'],
            'previous_session_version': previous['workbench_session_version'],
            'model_id': request.model_id, 'source_revision': job['source_revision'],
            'semantic_frozen_digest': digest(job['semantic_frozen']),
            'structure_digest': digest(job['semantic_original_structure']),
            'native_digest': digest(job['semantic_original_native']),
            'rejected_proposal': deepcopy(proposal), 'role_diagnostics': issues,
            'shape_diagnostics': {'missing_count': len(shape['missing_atoms']),
                'extra_count': len(shape['extra_atoms']), 'repair_owner_ids': owners,
                'missing_atoms': shape['missing_atoms'][:40], 'extra_atoms': shape['extra_atoms'][:40]},
            'repair_policy': 'same_source_part_same_owner_paths_and_diagnosed_roles_only'}
        return {**value, 'digest': digest(value)}
    except (ValueError, KeyError, IndexError, TypeError):
        return None


def validate_feedback(feedback, job=None, model_id=None):
    if feedback and (feedback.get('accepted') is not False
            or feedback.get('digest') != digest({k: v for k, v in feedback.items() if k != 'digest'})):
        raise ValueError('NATIVE_SEMANTIC_FEEDBACK_CHANGED')
    if feedback and job:
        expected = {'source_revision': job['source_revision'],
            'workbench_session_id': job['workbench_session_id'],
            'target_session_version': job['workbench_target_version'],
            'semantic_frozen_digest': digest(job['semantic_frozen']),
            'structure_digest': digest(job['semantic_original_structure']),
            'native_digest': digest(job['semantic_original_native'])}
        if any(feedback.get(key) != value for key, value in expected.items()):
            raise ValueError('NATIVE_SEMANTIC_FEEDBACK_CONTEXT_CHANGED')
    if feedback and model_id is not None and feedback.get('model_id') != model_id:
        raise ValueError('NATIVE_SEMANTIC_FEEDBACK_MODEL_CHANGED')


def validate_bounded_repair(response, feedback):
    if not feedback: return
    validate_feedback(feedback)
    from .native_proposal import internal_proposal
    old, new = internal_proposal(feedback['rejected_proposal']), internal_proposal(response)
    for key in old.keys() - {'bindings', 'component_roles', 'asset_semantics'}:
        if old[key] != new.get(key): raise ValueError('NATIVE_SEMANTIC_REPAIR_FROZEN_FIELD_CHANGED')
    permitted = set(feedback['shape_diagnostics']['repair_owner_ids'])
    role_changes = {item['selector']: set(item['allowed_roles']) for item in feedback['role_diagnostics']}
    before = {item['selector']: item for item in old['component_roles']}
    after = {item['selector']: item for item in new['component_roles']}
    if len(before) != len(old['component_roles']) or len(after) != len(new['component_roles']):
        raise ValueError('NATIVE_SEMANTIC_REPAIR_ROLE_DUPLICATE')
    mapping = {}
    def bind(left, right):
        if len(left) != len(right): raise ValueError('NATIVE_SEMANTIC_REPAIR_ATOMS_CHANGED')
        for source, target in zip(left, right, strict=True):
            owner = source.split('/')[0]
            if (target.split('/')[0] != owner or (source != target and owner not in permitted)
                    or source.startswith('context/') and source != target):
                raise ValueError('NATIVE_SEMANTIC_REPAIR_OWNER_OR_CONTEXT_CHANGED')
            if owner in permitted and not re.fullmatch(re.escape(owner) + r'/prompt/(?:0|[1-9][0-9]?)', target):
                raise ValueError('NATIVE_SEMANTIC_REPAIR_SCALAR_PATH_REQUIRED')
            mapping[source] = target
    if len(old['bindings']) != len(new['bindings']): raise ValueError('NATIVE_SEMANTIC_REPAIR_ANCHORS_CHANGED')
    for left, right in zip(old['bindings'], new['bindings'], strict=True):
        if any(left.get(key) != right.get(key) for key in ('paragraph_id', 'action', 'answer_space_for')):
            raise ValueError('NATIVE_SEMANTIC_REPAIR_ANCHORS_CHANGED')
        if len(left['selectors']) != len(right['selectors']) or set(left['images']) != set(right['images']):
            raise ValueError('NATIVE_SEMANTIC_REPAIR_ATOMS_CHANGED')
        for a, b in zip(left['selectors'], right['selectors'], strict=True):
            bind(flatten_selectors([a]), flatten_selectors([b]))
        for rid in left['images']: bind([left['images'][rid]], [right['images'][rid]])
    if len(set(mapping.values())) != len(mapping): raise ValueError('NATIVE_SEMANTIC_REPAIR_PROJECTION_COLLISION')
    for owner in permitted:
        paths = [target for source, target in mapping.items() if source.split('/')[0] == owner]
        if paths != [f'{owner}/prompt/{index}' for index in range(len(paths))]:
            raise ValueError('NATIVE_SEMANTIC_REPAIR_SOURCE_ORDER_REQUIRED')
    for selector, item in before.items():
        candidate = after.get(mapping.get(selector))
        if not candidate: raise ValueError('NATIVE_SEMANTIC_REPAIR_ROLES_CHANGED')
        expected = {**item, 'selector': mapping[selector]}
        if selector in role_changes:
            if candidate.get('role') not in role_changes[selector]:
                raise ValueError('NATIVE_SEMANTIC_REPAIR_ROLE_NOT_ALLOWED')
            expected['role'] = candidate['role']
        if expected != candidate: raise ValueError('NATIVE_SEMANTIC_REPAIR_ROLES_CHANGED')
    if len(after) != len(before): raise ValueError('NATIVE_SEMANTIC_REPAIR_ROLES_CHANGED')
    assets = {mapping[selector]: value for selector, value in old['asset_semantics'].items()}
    if assets != new['asset_semantics']: raise ValueError('NATIVE_SEMANTIC_REPAIR_ASSETS_CHANGED')
