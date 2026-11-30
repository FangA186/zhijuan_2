"""Allowlist author context; raw reference/source records never reach student roles."""
from copy import deepcopy

SPEC_SCALARS = ('curriculum_selection', 'stage', 'stage_year', 'grade_label', 'subject_code', 'subject_label', 'textbook',
                'module', 'curriculum_system', 'purpose', 'usage_context', 'delivery_mode',
                'total_score_x100', 'duration_minutes', 'additional_prompt', 'generation_mode', 'listening_config')
SLOT_FIELDS = ('curriculum_selection', 'slot_id', 'kind', 'score_x100', 'target_topic', 'knowledge_ids', 'cognitive_target',
               'estimated_difficulty', 'answer_space_lines', 'section_id', 'section_title',
               'section_order', 'order', 'template_slot_id', 'material_group_id', 'material_id',
               'chapter_id', 'design_brief', 'question_revision_id', 'spec_revision', 'plan_revision')


def pick(value, fields):
    return {key: deepcopy(value[key]) for key in fields if key in value}


def author_spec(spec):
    clean = pick(spec, SPEC_SCALARS)
    clean['taught_scope'] = pick(spec.get('taught_scope', {}),
        ('topics', 'excluded_topics', 'permitted_methods', 'scope_confirmed'))
    if spec.get('chinese_config'):
        clean['chinese_config'] = pick(spec['chinese_config'], ('poetry_list', 'theme_prompt', 'writing_prompt'))
    if spec.get('listening_config'):
        clean['listening_config'] = pick(spec['listening_config'],
            ('sentence_read_count', 'dialogue_read_count', 'passage_read_count'))
    if spec.get('english_constraints'):
        clean['english_constraints'] = pick(spec['english_constraints'],
            ('allowed_vocabulary', 'passage_themes', 'theme_prompt', 'requires_manual_review'))
    if spec.get('provided_materials'):
        # Only teacher-authorized student materials; never reinterpret reference source text as these.
        clean['provided_materials'] = [pick(item, ('id', 'title', 'text'))
            for item in spec['provided_materials'] if item.get('rights_confirmed') is True]
    return clean


def author_slot(slot):
    clean = pick(slot, SLOT_FIELDS)
    if 'public_atomic_masses' in slot:
        from .student_public_reference import atomic_masses
        clean['public_atomic_masses'] = atomic_masses(slot['public_atomic_masses'])
    binding = slot.get('chinese_binding')
    if isinstance(binding, dict):
        clean['chinese_binding'] = pick(binding, ('kind', 'allowed_works', 'writing_prompt', 'theme_prompt'))
    if 'native_content_requirements' in slot:
        clean['native_content_requirements'] = native_requirements(slot['native_content_requirements'])
    if 'shared_choice_bank' in slot:
        from services.reference_layout.native_shared_choice_projection import validate_bank_contract
        clean['shared_choice_bank'] = validate_bank_contract(slot['shared_choice_bank'])
    if 'native_inline_sequence' in slot: clean['native_inline_sequence'] = deepcopy(slot['native_inline_sequence'])
    if slot.get('child_slots'):
        clean['child_slots'] = [author_slot(child) for child in slot['child_slots']]
    return clean


def author_revision(request):
    if not request:
        return None
    clean = pick(request, ('instruction',))
    if isinstance(request.get('previous_candidate'), dict):
        from services.agent_runtime.validation.schema_validator import validate_public_question
        public = deepcopy(request['previous_candidate'].get('public'))
        validate_public_question(public)
        clean['previous_candidate'] = {'public': public}
    if isinstance(request.get('overflow_regions'), list):
        clean['overflow_regions'] = [pick(item, ('question_ref', 'template_slot_id',
            'material_group_id', 'is_material', 'content_capacity')) for item in request['overflow_regions']]
    return clean


def native_requirements(value):
    import re
    if not isinstance(value, list) or len(value) > 300:
        raise ValueError('Invalid native public component requirements')
    result = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError('Invalid native component')
        path = item.get('component_path')
        if not isinstance(path, str) or not re.fullmatch(
                r'(?:prompt/\d+(?:/header/\d+|/cell/\d+/\d+)?|option/[A-Za-z0-9_-]{1,64}/\d+)', path):
            raise ValueError('Invalid native component selector')
        parts = path.split('/')
        block_index = int(parts[1] if parts[0] == 'prompt' else parts[2])
        if block_index >= 100:
            raise ValueError('Native block index exceeds public contract')
        if '/header/' in path and int(parts[-1]) >= 20:
            raise ValueError('Native table header exceeds public contract')
        if '/cell/' in path and (int(parts[-2]) >= 100 or int(parts[-1]) >= 20):
            raise ValueError('Native table cell exceeds public contract')
        if item.get('type') not in {'text', 'asset'}:
            raise ValueError('Unsupported native component type')
        if item.get('source_container') != 'inline' or item.get('capacity_policy') != 'preserve_container_no_truncation':
            raise ValueError('Unsupported native capacity policy')
        from .student_native_readability import display_facts
        from .student_native_diagrams import safe_semantics
        from services.reference_layout.native_semantics_public import public_semantics
        result.append({**pick(item, ('component_path', 'type', 'source_container', 'capacity_policy')),
                       **safe_semantics(item), **public_semantics(item), **display_facts(item)})
        if 'native_diagram_blank_indices' in item:
            from .student_diagram_blanks import blank_indices
            if item.get('diagram_kind')!='mind_map':raise ValueError('NATIVE_DIAGRAM_BLANKS_INVALID')
            result[-1]['native_diagram_blank_indices']=blank_indices(item['native_diagram_blank_indices'],item['diagram_shape'])
        if 'native_printed_score_parts' in item:
            from .student_score_parts import validate_score_parts
            result[-1]['native_printed_score_parts']=validate_score_parts(item['native_printed_score_parts'])
        if 'native_text_format' in item:
            from services.reference_layout.native_text_formats import validate_format
            result[-1]['native_text_format']=validate_format(item['native_text_format'])
        if 'native_blank_grid' in item:
            from .student_blank_grids import validate_grid_contract
            result[-1]['native_blank_grid']=validate_grid_contract(item['native_blank_grid'])
        if 'native_text_frame' in item:
            frame = item['native_text_frame']
            if (not isinstance(frame, dict)
                    or set(frame) != {'width_pt', 'height_pt', 'font_size_pt', 'line_height_pt'}
                    or any(type(value) not in (int, float) or not 1 <= value <= 5000
                           for value in frame.values())):
                raise ValueError('NATIVE_TEXT_FRAME_INVALID')
            result[-1]['native_text_frame'] = {key: float(value) for key, value in frame.items()}
    if len({item['component_path'] for item in result}) != len(result):
        raise ValueError('Duplicate native component selector')
    return result


def component_shape_matches(public, slot):
    """Check frozen native selectors after diagrams become trusted public assets."""
    from services.reference_layout.native_shared_choice_projection import shape_projection
    try: public = shape_projection(public,slot)
    except (ValueError,KeyError,TypeError,IndexError): return False
    if 'native_content_requirements' in slot and 'answer_space_lines' in slot:
        lines = public.get('answer_space_lines')
        if type(lines) is not int or lines != slot['answer_space_lines']:
            return False
    from services.reference_layout.native_public_shapes import component_differences
    try:
        if any(component_differences(public, slot)): return False
    except (KeyError, TypeError, ValueError): return False
    for requirement in native_requirements(slot.get('native_content_requirements', [])):
        parts = requirement['component_path'].split('/')
        try:
            blocks = public['prompt'] if parts[0] == 'prompt' else next(
                option['content'] for option in public['options'] if option['id'] == parts[1])
            index = 1 if parts[0] == 'prompt' else 2
            block = blocks[int(parts[index])]
            tail = parts[index + 1:]
            if tail:
                if block['type'] != 'table' or requirement['type'] != 'text':
                    return False
                text = (block['headers'][int(tail[1])] if tail[0] == 'header'
                        else block['rows'][int(tail[1])][int(tail[2])])
                if not isinstance(text, str) or not text.strip():
                    return False
            elif block['type'] != requirement['type']:
                return False
            if requirement['type'] == 'text':
                from services.reference_layout.native_semantics_public import component_text, semantic_text_matches
                if not semantic_text_matches(component_text(block, requirement['component_path']), requirement):
                    return False
                if 'native_printed_score_parts' in requirement:
                    from .student_score_parts import score_parts_match
                    if not score_parts_match(component_text(block,requirement['component_path']),requirement['native_printed_score_parts']):return False
                if 'native_text_format' in requirement:
                    from services.reference_layout.native_text_formats import matches_format
                    if not matches_format(component_text(block,requirement['component_path']),requirement['native_text_format'],requirement.get('numbering_role')):return False
            elif requirement['type'] == 'asset':
                from .student_native_diagrams import asset_shape_matches
                if not asset_shape_matches(block, requirement):
                    return False
                if 'native_diagram_blank_indices' in requirement:
                    from .student_diagram_blanks import asset_blank_positions_match
                    if not asset_blank_positions_match(block,requirement):return False
                if 'native_blank_grid' in requirement:
                    from .student_blank_grids import grid_pair_matches
                    if not grid_pair_matches(public,requirement,slot['native_content_requirements']):return False
        except (KeyError, IndexError, StopIteration, TypeError, ValueError):
            return False
    children = public.get('children', [])
    frozen = slot.get('child_slots', [])
    return len(children) == len(frozen) and all(component_shape_matches(child, source)
        for child, source in zip(children, frozen))
