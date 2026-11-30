"""Author-safe shape requirements compiled from private source mappings."""
from services.reference_layout.native_selectors import flatten_selectors


def content_requirements(manifest, question_slots, asset_semantics=None, *, project_components=True, semantic_profile=None):
    from services.reference_layout.native_components import component_projection
    if semantic_profile:
        from services.reference_layout.native_semantics_projection import semantic_projection
        projected = semantic_projection(manifest, question_slots)
    else:
        projected = component_projection(manifest, question_slots) if project_components else {}
    result = {slot: [] for slot in question_slots.values()}
    seen = set()
    for entry in manifest['entries']:
        for selector, kind in [(value, 'text') for value in flatten_selectors(entry['selectors'])] + [
                (value, 'asset') for value in flatten_selectors(list(entry['images'].values()))]:
            owner, _, path = selector.partition('/')
            if owner not in question_slots: continue
            if selector in seen: raise ValueError('NATIVE_REQUIREMENT_DUPLICATE')
            seen.add(selector)
            target, path = projected.get(selector, (question_slots[owner], path))
            result[target].append({'component_path': path, 'type': kind,
                'source_container': 'inline', 'capacity_policy': 'preserve_container_no_truncation',
                **((asset_semantics or {}).get(selector, {})),
                **({k: v for k, v in semantic_profile['components'][selector].items()
                    if k not in {'source_order', 'label_owner_id'}} if semantic_profile else {})})
    if projected:
        order = {value: index for index, value in enumerate(projected.values())}
        for target, items in result.items():
            items.sort(key=lambda item: order[(target, item['component_path'])])
    return result


def answer_space_requirements(manifest, question_slots, semantic_profile=None):
    """Count only verified ordinary blank paragraphs, never blanks inside assets."""
    result = {slot: 0 for slot in question_slots.values()}
    for entry in manifest['entries']:
        owner = entry.get('answer_space_for')
        if not owner:
            continue
        if owner not in question_slots:
            raise ValueError('NATIVE_ANSWER_SPACE_ACTION_OR_OWNER_INVALID')
        if entry['action'] == 'replace' and semantic_profile:
            texts = flatten_selectors(entry.get('selectors', []))
            images = flatten_selectors(list(entry.get('images', {}).values()))
            components = semantic_profile.get('components') or {}
            if (not texts and not images or any(s.partition('/')[0] != owner for s in texts+images)
                    or any(components.get(s,{}).get('role')!='response_blank' for s in texts)
                    or any(components.get(s,{}).get('role')!='diagram' for s in images)):
                raise ValueError('NATIVE_INLINE_ANSWER_SPACE_BINDING_INVALID')
            continue  # Inline blank markers/grids are public components, not extra paragraphs.
        if entry['action'] != 'blank':
            raise ValueError('NATIVE_ANSWER_SPACE_ACTION_OR_OWNER_INVALID')
        key = question_slots[owner]
        result[key] += 1
        if result[key] > 100:
            raise ValueError('NATIVE_ANSWER_SPACE_PUBLIC_LIMIT_EXCEEDED')
    return result


def attach_native_requirements(spec, template_context, exam_id):
    if spec.get('generation_mode') != 'student_only' or exam_id == 'current': return template_context
    from .repository import WorkbenchRepository
    from .native_template_workflow import native_admission
    session = WorkbenchRepository().get(exam_id)
    record = (session or {}).get('state', {}).get('native_template')
    if not record: return template_context
    native_admission(session)
    import copy
    context = copy.deepcopy(template_context)
    requirements = content_requirements(record['manifest'], record['question_slots'], record.get('asset_semantics'),
        semantic_profile=record.get('semantic_profile'))
    spaces = answer_space_requirements(record['manifest'], record['question_slots'], record.get('semantic_profile'))
    for section in context['structure']['sections']:
        for slot in section['slots']:
            key = slot.get('template_slot_id') or slot.get('slot_id')
            if key not in requirements: raise ValueError('NATIVE_TEMPLATE_SLOT_REQUIREMENT_MISSING')
            slot['native_content_requirements'] = requirements[key]
            slot['answer_space_lines'] = spaces[key]
        for group in section.get('material_groups', []):
            group_id = group.get('material_group_id') or group.get('group_id')
            group['native_content_requirements'] = requirements.get(group_id, [])
            group['answer_space_lines'] = spaces.get(group_id, 0)
            for slot in group.get('slots', []):
                key = slot.get('template_slot_id') or slot.get('slot_id')
                if key in requirements:
                    slot['native_content_requirements'] = requirements[key]
                    slot['answer_space_lines'] = spaces[key]
    return context
