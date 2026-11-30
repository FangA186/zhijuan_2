"""Recompile existing native bindings after score/type completion only."""

def recompile_structure(record, old_structure, new_structure, bundle):
    """Completion can change scores/kinds, never silently retarget source IDs."""
    from .native_template_workflow import freeze_native, question_slots, compile_proposal
    if not record: return None
    freeze_native(record, old_structure, bundle)
    if question_slots(old_structure) != question_slots(new_structure):
        raise ValueError('NATIVE_STRUCTURE_IDENTITIES_CHANGED')
    manifest = record['manifest']
    from services.reference_layout.native_textboxes import strip_auto_binding_metadata
    proposal = {'schema_version': 1, 'source_sha256': manifest['source_sha256'],
        'student_section_id': manifest.get('student_section_id'), 'asset_semantics': record.get('asset_semantics', {}),
        'bindings': [strip_auto_binding_metadata(entry) for entry in manifest['entries']]}
    return compile_proposal(bundle, new_structure, proposal, semantic_profile=record.get('semantic_profile'),
        normalization=record.get('source_normalization'),
        preserve_all_sections=manifest.get('section_policy') == 'PRESERVE_ALL_SOURCE_SECTIONS')
