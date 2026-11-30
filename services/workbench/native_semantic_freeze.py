"""Rebuild semantic profile on every freeze; v1 records retain their exact snapshot."""
from services.reference_layout.native_semantics import compile_profile, question_slots_v2


def validate_profile(source, structure, record):
    profile = record.get('semantic_profile')
    if profile is None: return None
    if profile.get('version') not in {2,3}: raise ValueError('NATIVE_SEMANTIC_VERSION_INVALID')
    rebuilt = compile_profile(source, structure, record['manifest'], profile['component_roles'], version=profile['version'])
    if rebuilt != profile or record['question_slots'] != question_slots_v2(structure):
        raise ValueError('NATIVE_SEMANTIC_PROFILE_CHANGED')
    return profile['digest']
