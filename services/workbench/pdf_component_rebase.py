"""Rebase a frozen PDF-component binding onto a source-proven structure revision.

Only question `kind` metadata proven by the source caption may change; the
binding's source coverage, geometry, scores and template targets stay frozen.
Any other structure difference is rejected instead of silently re-bound.
"""
from copy import deepcopy

from services.reference_layout.native_semantics import question_slots_v2
from .plan_resume_guard import digest


def _walk(structure):
    result = {}

    def visit(items):
        for item in items:
            result[item['id']] = item
            visit(item.get('children') or [])
    for section in structure['sections']:
        visit(section['questions'])
    return result


def _normalized(structure, kinds):
    value = deepcopy(structure)
    for item in _walk(value).values():
        if item['id'] in kinds:
            item['kind'] = kinds[item['id']]
    value['version'] = 0
    return value


def rebase_structure(binding, old_structure, new_structure, proof):
    """Return a new binding whose only change is the structure identity/proof."""
    if (not isinstance(binding, dict) or binding.get('structure_digest') != digest(old_structure)
            or binding.get('digest') != digest({k: v for k, v in binding.items() if k != 'digest'})):
        raise ValueError('PDF_COMPONENT_BINDING_STALE')
    ids = proof.get('source_question_ids') if isinstance(proof, dict) else None
    if not isinstance(ids, list) or not ids or len(set(ids)) != len(ids):
        raise ValueError('SOURCE_CHOICE_PROOF_REQUIRED')
    old, new = _walk(old_structure), _walk(new_structure)
    if set(old) != set(new):
        raise ValueError('STRUCTURE_QUESTION_SET_CHANGED')
    changed = {}
    for question_id in ids:
        before, after = old.get(question_id), new.get(question_id)
        if not before or not after or before.get('children') or after.get('children'):
            raise ValueError('SOURCE_CHOICE_QUESTION_NOT_LEAF')
        if before.get('kind') != 'multiple_choice' or after.get('kind') != 'single_choice':
            raise ValueError('SOURCE_CHOICE_KIND_NOT_PROVEN')
        changed[question_id] = after['kind']
    if _normalized(old_structure, changed) != _normalized(new_structure, changed):
        raise ValueError('STRUCTURE_CHANGED_BEYOND_CHOICE_KIND')
    if int(new_structure.get('version') or 0) != int(old_structure.get('version') or 0) + 1:
        raise ValueError('STRUCTURE_VERSION_NOT_INCREMENTED')
    if question_slots_v2(old_structure) != question_slots_v2(new_structure):
        raise ValueError('PDF_COMPONENT_TARGETS_CHANGED')
    if list(proof.get('section_ids') or []) != sorted(set(proof.get('section_ids') or [])):
        raise ValueError('SOURCE_CHOICE_SECTION_PROOF_INVALID')
    updated = deepcopy(binding)
    updated['structure_digest'] = digest(new_structure)
    updated['structure_revision_proof'] = deepcopy(proof)
    updated['digest'] = digest({k: v for k, v in updated.items() if k != 'digest'})
    return updated
