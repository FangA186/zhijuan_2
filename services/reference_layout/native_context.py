"""Whitelisted public exam metadata atoms; never accept raw source prose."""


def native_public_context(spec, structure):
    result = {}
    for field in ('title', 'grade_label', 'subject_label'):
        value = spec.get(field)
        if isinstance(value, str) and value.strip():
            result[f'context/{field}'] = value
    grade, subject = spec.get('grade_label'), spec.get('subject_label')
    if all(isinstance(value, str) and value.strip() for value in (grade, subject)):
        result['context/grade_subject_label'] = grade.strip() + subject.strip()
    score = spec.get('total_score_x100')
    if type(score) is int and score > 0:
        result['context/total_score'] = f'{score / 100:g}'
    duration = spec.get('duration_minutes')
    if type(duration) is int and duration > 0:
        result['context/duration_minutes'] = str(duration)
    sections = spec.get('sections') or structure.get('sections') or []
    for section in sections:
        identifier, title = section.get('id'), section.get('title')
        if isinstance(identifier, str) and isinstance(title, str) and title.strip():
            key = f'context/section/{identifier}/title'
            if key in result:
                raise ValueError('NATIVE_CONTEXT_SECTION_DUPLICATE')
            result[key] = title
    return result
