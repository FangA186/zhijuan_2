"""Source-proven finite-choice layout tables, distinct from semantic data grids."""
import re
from .native_model import q, text, NS

LABEL = re.compile(r'^\s*([A-Da-d])[．.、]\s*\S')


def option_table_labels(table):
    if table is None or len(list(table.iter(q('tbl')))) != 1:
        return {}
    cells = [c for r in table.findall(q('tr')) for c in r.findall(q('tc'))]
    if not 2 <= len(cells) <= 4:
        return {}
    result = {}
    for cell in cells:
        if cell.find('w:tcPr/w:vMerge', NS) is not None or cell.find('w:tcPr/w:gridSpan', NS) is not None:
            return {}
        paragraphs = [p for p in cell.findall(q('p')) if text(p).strip()]
        if len(paragraphs) != 1:
            return {}
        match = LABEL.match(text(paragraphs[0]))
        if not match:
            return {}
        result[paragraphs[0]] = match[1]
    letters = list(result.values())
    if letters not in [list('ABCD'[:len(cells)]), list('abcd'[:len(cells)])]:
        return {}
    return result


def validate_table_role(fact, role, selector, table_roles):
    label = fact.get('source_option_label')
    if label:
        pieces = selector.split('/')
        if role != 'option' or len(pieces) != 4 or pieces[1:3] != ['option', label]:
            raise ValueError('NATIVE_OPTION_TABLE_BINDING_REQUIRED')
    elif fact['table_coordinates'] is not None and role not in table_roles | {'response_blank'}:
        raise ValueError('NATIVE_SEMANTIC_TABLE_ROLE_REQUIRED')
    if role in table_roles and fact['table_coordinates'] is None:
        raise ValueError('NATIVE_SEMANTIC_TABLE_CONTAINER_REQUIRED')
