"""Separate a teacher-declared blank layout from answer-free question constraints."""
from copy import deepcopy


def layout_only_author_payload(payload):
    outline = payload['spec'].get('content_outline', {})
    if outline.get('reference_content_mode') != 'layout_only':
        return payload
    result = deepcopy(payload)
    structure = result.pop('reference_structure', {})
    result['reference_layout_context'] = {
        'template_id': structure.get('template_id'),
        'layout': structure.get('layout', {}),
        'section_titles': [s['title'] for s in structure.get('sections', []) if s.get('title')],
        'use': 'LAYOUT_ONLY',
        'instruction': '空白版式模板没有可用于锁定新卷题量的实际试题。题量、题型和材料分组以教师命题要求为准。',
    }
    result['reference_usage'] = {
        'teacher_confirmed': True,
        'question_count_source': 'teacher_requirements',
        'placeholder_numbers_are_question_constraints': False,
        'allow_ai_question_count_planning': True,
    }
    return result


def confirmed_requirements(values):
    text = values.get('content_requirements')
    if text is None or text == '':
        return []
    if values.get('reference_question_policy') != 'layout_only':
        raise ValueError('新卷题量补充仅用于空白版式模板')
    if not isinstance(text, str) or not text.strip() or len(text) > 6000:
        raise ValueError('请填写不超过6000字的新卷题量与分组要求')
    from services.requirements.sources import chunks
    return chunks('confirmed-layout-requirements', text.strip(), '教师本次确认的新卷要求；与较早题量原话冲突时以本次确认为准')
