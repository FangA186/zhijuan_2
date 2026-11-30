"""Bound semantic rebinding to existing student containers and unchanged image shapes."""
from services.reference_layout.native_selectors import flatten_selectors


def validate_rebind_scope(structure, previous, proposal):
    before = previous['manifest']
    if (proposal['source_sha256'] != before['source_sha256']
            or proposal.get('student_section_id') != before.get('student_section_id')):
        raise ValueError('NATIVE_SEMANTIC_SOURCE_CHANGED')
    old = {entry['paragraph_id']: entry for entry in before['entries']}
    new = {entry['paragraph_id']: entry for entry in proposal['bindings']}
    if set(old) != set(new): raise ValueError('NATIVE_SEMANTIC_SOURCE_ANCHORS_CHANGED')
    grouped = set()
    def walk(question, active=False):
        active = active or bool(question.get('material_group_id'))
        if active: grouped.add(question['id'])
        for child in question.get('children', []): walk(child, active)
    for section in structure['sections']:
        for question in section['questions']: walk(question)
    expected_assets = {}
    for pid, prior in old.items():
        current = new[pid]
        if any(prior.get(k) != current.get(k) for k in ('action', 'answer_space_for')):
            raise ValueError('NATIVE_SEMANTIC_SOURCE_ACTION_CHANGED')
        if len(prior['selectors']) != len(current['selectors']):
            raise ValueError('NATIVE_SEMANTIC_TEXT_PARTS_CHANGED')
        for old_part, new_part in zip(prior['selectors'], current['selectors'], strict=True):
            old_atoms, new_atoms = flatten_selectors([old_part]), flatten_selectors([new_part])
            if len(old_atoms) != len(new_atoms):
                raise ValueError('NATIVE_SEMANTIC_SOURCE_ATOMS_CHANGED')
            # Context is not part of public atom closure. Freezing it per source
            # part prevents a grouped public atom disappearing into that bypass.
            if ([atom for atom in old_atoms if atom.startswith('context/')]
                    != [atom for atom in new_atoms if atom.startswith('context/')]):
                raise ValueError('NATIVE_SEMANTIC_CONTEXT_PARTITION_CHANGED')
        owners = {s.split('/')[0] for s in flatten_selectors(prior['selectors']) + flatten_selectors(list(prior['images'].values()))}
        if not owners & grouped:
            for key in ('selectors', 'images'):
                if prior[key] != current[key]: raise ValueError('NATIVE_SEMANTIC_OUTSIDE_SCOPE')
        if set(prior['images']) != set(current['images']):
            raise ValueError('NATIVE_SEMANTIC_IMAGES_CHANGED')
        for rid, selector in current['images'].items():
            old_images = flatten_selectors([prior['images'][rid]])
            new_images = flatten_selectors([selector])
            if len(old_images) != len(new_images): raise ValueError('NATIVE_SEMANTIC_IMAGE_GROUP_CHANGED')
            for old_selector, new_selector in zip(old_images, new_images):
                expected_assets[new_selector] = previous['asset_semantics'][old_selector]
    if proposal.get('asset_semantics', {}) != expected_assets:
        raise ValueError('NATIVE_SEMANTIC_IMAGE_SHAPE_CHANGED')
