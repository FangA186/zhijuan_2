"""Strict allowlist and deterministic checks for author-visible semantic capacity."""
import re

FIELDS = ('role', 'max_characters', 'table_coordinates', 'printed_label', 'numbering_role', 'inline_fragment', 'required_task')


def public_semantics(item):
    if 'role' not in item: return {}
    from .native_semantics import ROLES
    if item['role'] not in ROLES: raise ValueError('NATIVE_SEMANTIC_ROLE_INVALID')
    limit = item.get('max_characters')
    if limit is not None and (type(limit) is not int or not 1 <= limit <= 20000):
        raise ValueError('NATIVE_SEMANTIC_CAPACITY_INVALID')
    coords = item.get('table_coordinates')
    if coords is not None and (set(coords) != {'table', 'row', 'column', 'column_span'}
            or any(type(v) is not int or v < 0 or v > 1000 for v in coords.values())
            or coords['column_span'] < 1):
        raise ValueError('NATIVE_SEMANTIC_TABLE_COORDINATES_INVALID')
    label = item.get('printed_label')
    from .native_printed_labels import identity
    project_label = isinstance(label, str) and identity(label) is not None and identity(label)[0] == 'project'
    if label is not None and (not isinstance(label, str) or len(label) > 24
                             or (not project_label and not re.fullmatch(r'[0-9一二三四五六七八九十①②③④⑤⑥⑦⑧⑨⑩（）().、．\s]+', label))):
        raise ValueError('NATIVE_SEMANTIC_PRINTED_LABEL_INVALID')
    if 'numbering_role' in item:
        from .native_numbering_roles import check_generated_numbering
        check_generated_numbering('', item['numbering_role'])
    result = {k: item[k] for k in FIELDS if k in item}
    return result


def component_text(block, path):
    tail = path.split('/')[2:] if path.startswith('prompt/') else path.split('/')[3:]
    if tail: return block['headers'][int(tail[1])] if tail[0] == 'header' else block['rows'][int(tail[1])][int(tail[2])]
    return block.get('text')


def semantic_text_matches(text, requirement):
    if 'role' not in requirement: return True
    if not isinstance(text, str) or not text.strip(): return False
    if requirement.get('required_task') == 'translation' and not re.search(r'译|\btranslate\b', text, re.I): return False
    if requirement.get('inline_fragment') and re.search(r'[_＿]{2,}|[①②③④⑤⑥⑦⑧⑨⑩]',text): return False
    limit = requirement.get('max_characters')
    if limit is not None and len(text.strip()) > limit: return False
    if requirement['role'] == 'response_blank':
        from .native_semantics import RESPONSE_MARKS
        if not RESPONSE_MARKS.fullmatch(text): return False
    if requirement['role'] == 'rating' and not re.fullmatch(r'[★☆√×□☑☐\s]{1,12}', text): return False
    numbering = requirement.get('numbering_role')
    if numbering:
        from .native_numbering_roles import check_generated_numbering
        try: check_generated_numbering(text, numbering)
        except ValueError: return False
    return True
