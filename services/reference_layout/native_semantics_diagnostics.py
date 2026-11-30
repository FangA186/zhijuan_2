"""Bounded public-only semantic feedback for student repair; never source prose."""
from .native_semantics_public import component_text


def semantic_diagnostics(public, slot, *, limit=30):
    from .native_shared_choice_projection import shape_projection
    try: public = shape_projection(public,slot)
    except (ValueError,KeyError,TypeError,IndexError):
        return [{'local_id':public.get('local_id'),'reason':'NATIVE_SHARED_OPTION_BANK_MISMATCH'}]
    result = []
    def inspect(node, frozen):
        from .native_public_shapes import component_differences
        try:
            missing, extra = component_differences(node, frozen)
            for path, reason in [(p, 'MISSING_COMPONENT') for p in sorted(missing)] + [(p, 'UNMAPPED_COMPONENT') for p in sorted(extra)]:
                if len(result) < limit: result.append({'local_id': node.get('local_id'), 'component_path': path, 'reason': reason})
        except (KeyError, TypeError, ValueError):
            if len(result) < limit: result.append({'local_id': node.get('local_id'), 'reason': 'INVALID_COMPONENT_SHAPE'})
        for item in frozen.get('native_content_requirements', []):
            if 'role' not in item or len(result) >= limit: continue
            path = item['component_path']
            parts = path.split('/')
            try:
                blocks = node['prompt'] if parts[0] == 'prompt' else next(
                    option['content'] for option in node['options'] if option['id'] == parts[1])
                block = blocks[int(parts[1] if parts[0] == 'prompt' else parts[2])]
                if item['type'] != 'text':
                    if 'native_blank_grid' in item:
                        from services.exam.student_blank_grids import grid_pair_matches
                        if not grid_pair_matches(node,item,frozen.get('native_content_requirements',[])):
                            result.append({'local_id':node.get('local_id'),'component_path':path,'reason':'EMPTY_WRITING_GRID_AND_PROMPT_PAIR_REQUIRED'})
                    if item['type'] == 'asset' and 'native_display_frame_points' in item:
                        from services.exam.student_native_readability import figure_failure
                        error = figure_failure(block, item)
                        if error and len(result) < limit: result.append({'local_id': node.get('local_id'), 'component_path': path, 'reason': error, 'frame_points': item['native_display_frame_points'], 'minimum_label_points': 6})
                    continue
                text = component_text(block, path)
            except (KeyError, IndexError, StopIteration, TypeError, ValueError):
                text = None
            reasons = []
            if not isinstance(text, str) or not text.strip():
                reasons.append('TEXT_REQUIRED')
            else:
                capacity = item.get('max_characters')
                if capacity is not None and len(text.strip()) > capacity:
                    reasons.append('MAX_CHARACTERS_EXCEEDED')
                if (item.get('role') == 'passage' and isinstance(capacity, int) and capacity >= 60
                        and len(text.strip()) < capacity * 0.4):
                    reasons.append('PASSAGE_BLOCK_TOO_FRAGMENTED')
                if item.get('native_text_frame'):
                    from .native_text_capacity import fits_frame
                    if not fits_frame(text, item['native_text_frame']):
                        reasons.append('NATIVE_TEXT_OVERFLOW')
                if item['role'] == 'response_blank':
                    from .native_semantics import RESPONSE_MARKS
                    if not RESPONSE_MARKS.fullmatch(text): reasons.append('RESPONSE_BLANK_MARKERS_REQUIRED')
                if item['role'] == 'rating':
                    import re
                    if not re.fullmatch(r'[★☆√×□☑☐\s]{1,12}', text):
                        reasons.append('RATING_SYMBOLS_REQUIRED')
                if item.get('numbering_role'):
                    from .native_numbering_roles import check_generated_numbering
                    try: check_generated_numbering(text, item['numbering_role'])
                    except ValueError as exc:
                        reasons.append('NUMBERING_BODY_TEXT_REQUIRED_NOT_LABEL_ONLY'
                            if str(exc) == 'NATIVE_GENERATED_NUMBERING_BODY_REQUIRED' else 'NUMBERING_CONFLICT')
                if 'native_text_format' in item:
                    from .native_text_formats import matches_format
                    if not matches_format(text,item['native_text_format'],item.get('numbering_role')):reasons.append('SOURCE_TEXT_FORMAT_REQUIRED')
            for reason in reasons:
                if len(result) >= limit: break
                entry = {'local_id': node.get('local_id'), 'component_path': path,
                    'reason': reason, 'actual_length': len(text.strip()) if isinstance(text, str) else None,
                    'limit': item.get('max_characters')}
                if reason == 'NATIVE_TEXT_OVERFLOW' and item.get('native_text_frame'):
                    from .native_text_capacity import frame_budget
                    entry['one_line_unit_budget'] = frame_budget(item['native_text_frame'])
                    entry['cjk_counts_two_units'] = True
                result.append(entry)
        for child, child_slot in zip(node.get('children', []), frozen.get('child_slots', [])):
            inspect(child, child_slot)
    inspect(public, slot)
    return result
