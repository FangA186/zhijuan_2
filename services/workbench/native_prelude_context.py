"""System-owned prelude proofs; model bindings cannot turn metadata into question atoms."""
import hashlib
from services.reference_layout.native_manifest import digest
from services.reference_layout.native_selectors import flatten_selectors
from .native_prelude_facts import source_prelude_parts, NEW_SELECTORS
from .native_atomic_context import is_atomic_selector


def attach_trusted_prelude(payload, source, structure):
    proof = source_prelude_parts(source, structure)
    payload['trusted_context_parts'] = proof
    payload['trusted_context_rules'] = [
        'Every service-proven prelude paragraph/part must use exactly its supplied context selector with replace action.',
        'Never bind these parts to question/material owners or add component_roles for context selectors.',
        'Academic term is rendered as fresh blank metadata; source year is not a new paper requirement.',
        'Atomic masses are public numeric reference facts only, never source question or answer prose.']
    return proof


def compile_prelude_context(source, structure, bindings, component_roles=None, *, required=False, recognition_version=3):
    if recognition_version not in {1,2,3}: raise ValueError('NATIVE_PRELUDE_RECOGNITION_VERSION_UNSUPPORTED')
    expected = source_prelude_parts(source, structure, recognition_version=recognition_version) if required else []
    entries = {e['paragraph_id']: e for e in bindings}
    expected_parts = {(p['paragraph_id'], p['part_index']): p['selector'] for p in expected}
    protected = {p['selector'] for p in expected} | NEW_SELECTORS | ({'context/title'} | {'context/section/' + section['id'] + '/title'
        for section in structure.get('sections', [])} if required else set())
    for proof in expected:
        entry = entries.get(proof['paragraph_id']) or {}
        selectors = entry.get('selectors') or []
        index = proof['part_index']
        if (entry.get('action') != 'replace' or index >= len(selectors)
                or flatten_selectors([selectors[index]]) != [proof['selector']]):
            raise ValueError('NATIVE_PRELUDE_CONTEXT_BINDING_REQUIRED')
    for entry in bindings:
        pid = entry['paragraph_id']
        for index, part in enumerate(entry.get('selectors') or []):
            for selector in flatten_selectors([part]):
                if (selector in protected or is_atomic_selector(selector)) and expected_parts.get((pid, index)) != selector:
                    raise ValueError('NATIVE_PRELUDE_CONTEXT_SOURCE_NOT_PROVEN')
        if any(selector in protected or is_atomic_selector(selector) for selector in flatten_selectors(list(entry.get('images', {}).values()))):
            raise ValueError('NATIVE_PRELUDE_CONTEXT_IMAGE_FORBIDDEN')
    if any(role.get('selector') in protected or is_atomic_selector(role.get('selector')) for role in component_roles or []):
        raise ValueError('NATIVE_PRELUDE_CONTEXT_ROLE_FORBIDDEN')
    if not required: return None
    return {'schema_version': 1, 'validator': f'native-prelude-context.v{recognition_version}',
        'source_sha256': hashlib.sha256(source).hexdigest(),
        'structure_digest': digest(structure), 'parts': expected}


def prelude_identity(source, structure, record):
    proof = record.get('prelude_context')
    validator = (proof or {}).get('validator','native-prelude-context.v1')
    versions = {'native-prelude-context.v1':1,'native-prelude-context.v2':2,'native-prelude-context.v3':3}
    if validator not in versions: raise ValueError('NATIVE_PRELUDE_RECOGNITION_VERSION_UNSUPPORTED')
    rebuilt = compile_prelude_context(source, structure, record['manifest']['entries'],
        (record.get('semantic_profile') or {}).get('component_roles'),
        required=record.get('source_normalization') is not None, recognition_version=versions[validator])
    if rebuilt != proof: raise ValueError('NATIVE_PRELUDE_CONTEXT_PROOF_CHANGED')
    return {'prelude_context_digest': digest(proof)} if proof is not None else {}
