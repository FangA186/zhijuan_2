"""Bounded source-proven header prefixes and short same-leaf table blocks."""
from lxml import etree as ET
from .native_model import NS, q
from .native_pagination import _bindings, _hard_break
from .native_structural_layout import _set_keep_next
from .native_table_row_facts import row_facts


def _header_flag(row, enabled):
    properties = row.find('w:trPr', NS)
    if properties is None and enabled:
        properties = ET.Element(q('trPr'))
        row.insert(0, properties)
    if properties is None:
        return
    existing = properties.find('w:tblHeader', NS)
    if enabled:
        if existing is None:
            existing = ET.SubElement(properties, q('tblHeader'))
        existing.set(q('val'), '1')
    elif existing is not None:
        properties.remove(existing)


def _small_leaf_table(rows, facts, count, leaves):
    if (not 1 <= len(rows) <= 4 or not 1 <= len(rows) - count <= 3 or not all(facts)
            or any(_hard_break(p) for row in rows for p in row.iter(q('p')))):
        return None
    owners = set().union(*(fact[1] for fact in facts))
    targets = set().union(*(fact[2] for fact in facts))
    if len(owners) == len(targets) == 1 and next(iter(targets)) in leaves:
        return owners, targets
    return None


def _prefix(table, entries, components, aliases, identity, *, small):
    result, paragraph = [], table.getprevious()
    roles = {'question_heading', 'question_stem'} if small else {'material_title', 'question_heading'}
    for _ in range(4 if small else 1):
        if paragraph is None or paragraph.tag != q('p') or _hard_break(paragraph):
            break
        bindings = _bindings(entries.get(paragraph), components, aliases)
        if (not bindings or len(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS))) > 80
                or not {component.get('role') for _, component, _ in bindings} <= roles
                or {selector.split('/', 1)[0] for selector, _, _ in bindings} != identity[0]
                or {target.split('/', 1)[0] for _, _, target in bindings} != identity[1]):
            break
        _set_keep_next(paragraph, True)
        result.insert(0, entries[paragraph]['paragraph_id'])
        paragraph = paragraph.getprevious()
    return result


def table_pagination(root, entries, components, aliases, leaves):
    result = []
    body = root.find('w:body', NS)
    for table_index, table in enumerate(root.iter(q('tbl'))):
        if table.getparent() is not body:
            continue
        rows = table.findall('w:tr', NS)
        facts = [row_facts(row, table_index, index, entries, components, aliases) for index, row in enumerate(rows)]
        count = 0
        while count < len(rows) and facts[count] and facts[count][0] == {'table_header'}:
            count += 1
        if count == 0 or count > 4 or count == len(rows) or not facts[count]:
            continue
        for index, row in enumerate(rows):
            if facts[index]:
                _header_flag(row, index < count)
        small = _small_leaf_table(rows, facts, count, leaves)
        kept_rows = rows if small else rows[:count + 1]
        paragraphs = [p for row in kept_rows for p in row.iter(q('p'))]
        for index, paragraph in enumerate(paragraphs):
            _set_keep_next(paragraph, index < len(paragraphs) - 1)
        prefix = _prefix(table, entries, components, aliases, small or (facts[0][1], facts[0][2]), small=bool(small))
        result.append({'table': table_index, 'header_rows': list(range(count)), 'first_data_row': count,
            'caption': prefix[-1] if prefix else None, 'prefix_paragraphs': prefix,
            'small_leaf_table': bool(small)})
    return result
