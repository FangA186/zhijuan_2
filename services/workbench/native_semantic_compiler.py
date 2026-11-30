"""Compile an explicit semantic rebind response without changing source or structure."""
import json
from pathlib import Path
import jsonschema


def semantic_rebind_schema():
    return json.loads((Path(__file__).resolve().parents[2] /
                       'contracts/native-semantic-rebind-v1.schema.json').read_text())


def compile_semantic_rebind(bundle, structure, response, previous_record=None):
    jsonschema.validate(response, semantic_rebind_schema())
    from .native_template_workflow import compile_proposal
    from .native_proposal import internal_proposal
    from .native_semantic_guard import validate_rebind_scope
    if previous_record is None: raise ValueError('NATIVE_SEMANTIC_PREVIOUS_RECORD_REQUIRED')
    validate_rebind_scope(structure, previous_record, internal_proposal(response))
    proposal = {key: value for key, value in response.items() if key != 'component_roles'}
    record = compile_proposal(bundle, structure, proposal,
                              semantic_profile={'component_roles': response['component_roles']},
                              normalization=previous_record.get('source_normalization'),
        preserve_all_sections=previous_record['manifest'].get('section_policy') == 'PRESERVE_ALL_SOURCE_SECTIONS')
    from .structure_repair_shape import validate_shape_closure
    from services.reference_layout.native_semantics_projection import projection
    validate_shape_closure(record)
    projection(record)
    return record


def semantic_rebind_input(bundle, structure, record=None):
    from copy import deepcopy
    manifest = (record or {}).get('manifest', {})
    if not {'source_sha256', 'student_section_id'} <= manifest.keys():
        raise ValueError('NATIVE_SEMANTIC_FROZEN_MANIFEST_REQUIRED')
    frozen_manifest = {key: deepcopy(manifest[key]) for key in ('source_sha256', 'student_section_id')}
    from .native_template_workflow import parser_native_input
    from services.reference_layout.native_semantics import source_facts, question_slots_v2
    from .native_template_workflow import native_source
    normalization = (record or {}).get('source_normalization')
    facts = source_facts(native_source(bundle, normalization=normalization))
    inventory = parser_native_input(bundle, normalization=normalization)
    for item in inventory['paragraphs']:
        fact = facts[item['paragraph_id']]
        item['table_coordinates'] = fact['table_coordinates']
        item['source_order'] = fact['source_order']
    from .native_proposal import strict_proposal
    from services.reference_layout.native_selectors import flatten_selectors
    from services.reference_layout.native_textboxes import strip_auto_binding_metadata
    previous = [strip_auto_binding_metadata(entry)
                for entry in (record or {}).get('manifest', {}).get('entries', [])]
    previous = strict_proposal({'bindings': previous})['bindings']
    coverage = []
    for entry in previous:
        for index, selector in enumerate(entry['selectors']):
            count = sum(not item.startswith('context/') for item in flatten_selectors([selector]))
            if count:
                coverage.append({'paragraph_id': entry['paragraph_id'], 'part_index': index,
                    'kind': 'text', 'required_role_count': count})
        for image in entry['images']:
            coverage.append({'paragraph_id': entry['paragraph_id'], 'relationship_id': image['relationship_id'],
                'kind': 'image', 'required_role_count': 1})
    clean = deepcopy(structure)
    clean.pop('native_binding_proposal', None)
    from services.reference_layout.native_semantics import ROLES
    from services.reference_layout.native_semantic_roles import owner_role_contract
    slots = question_slots_v2(structure)
    return {'frozen_manifest': frozen_manifest,
            'structure': clean, 'native_source': inventory, 'allowed_semantic_roles': sorted(ROLES),
            'response_blank_policy': 'Only source-proven structural answer markers, e.g. circled numbers or underscores; never student answer prose.',
            'previous_bindings': previous,
            'required_component_role_count': sum(item['required_role_count'] for item in coverage),
            'required_component_role_parts': coverage,
            'fixed_asset_semantics': deepcopy((record or {}).get('asset_semantics', {})),
            'owner_role_contract': owner_role_contract(structure, slots), 'owner_targets': slots}
