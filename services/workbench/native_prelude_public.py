"""Fresh public metadata from proven slots and confirmed new-paper specification."""
from copy import deepcopy
from .native_prelude_facts import atomic_masses


def public_atomic_masses(record):
    from .native_atomic_context import is_atomic_selector
    values = []
    for part in (record.get('prelude_context') or {}).get('parts', []):
        if is_atomic_selector(part['selector']): values.extend(part['public_atomic_masses'])
    if not values: return []
    try:
        text = '可能用到的相对原子质量：' + ' '.join(row['element'] + '-' + row['mass'] for row in values)
        if atomic_masses(text) != values: raise ValueError('invalid facts')
    except (KeyError, TypeError, ValueError):
        raise ValueError('NATIVE_PRELUDE_PUBLIC_ATOMIC_FACTS_INVALID')
    return deepcopy(values)


def public_prelude_context(record, spec, structure):
    result = {}
    for proof in (record.get('prelude_context') or {}).get('parts', []):
        selector = proof['selector']
        from .native_form_prelude import form_public_value
        form = form_public_value(proof, spec)
        if form is not None:
            result[selector] = form
            continue
        from .native_exam_prelude import public_value
        general = public_value(proof, spec, structure)
        if general is not None:
            result[selector] = general
            continue
        if selector == 'context/title':
            title = spec.get('title')
            if not isinstance(title, str) or not title.strip():
                raise ValueError('NATIVE_PRELUDE_CONFIRMED_TITLE_REQUIRED')
            result[selector] = title
        elif selector.startswith('context/section/'):
            sid = selector.split('/')[2]
            sections = structure.get('sections') or []
            targets = spec.get('sections') or []
            index = next((i for i, section in enumerate(sections) if section['id'] == sid), None)
            if index is None or len(targets) != len(sections) or not targets[index].get('title'):
                raise ValueError('NATIVE_PRELUDE_CONFIRMED_SECTION_REQUIRED')
            result[selector] = targets[index]['title']
        elif selector == 'context/seat_label': result[selector] = '座号：'
        elif selector == 'context/academic_term': result[selector] = '____-____学年度第_学期'
        elif selector == 'context/exam_metrics':
            score, duration = spec.get('total_score_x100'), spec.get('duration_minutes')
            if type(score) is not int or score <= 0 or type(duration) is not int or duration <= 0:
                raise ValueError('NATIVE_PRELUDE_CONFIRMED_METRICS_REQUIRED')
            result[selector] = f'分值：{score / 100:g}分 时间：{duration}分钟'
        elif selector == 'context/atomic_masses' or selector.startswith('context/atomic_masses/part/'):
            public_atomic_masses(record)  # Validate the complete merged public fact list.
            result[selector] = ('可能用到的相对原子质量：' if proof.get('is_header', selector == 'context/atomic_masses') else '') + ' '.join(
                row['element'] + '-' + row['mass'] for row in proof['public_atomic_masses'])
    return result
