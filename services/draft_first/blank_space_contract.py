"""Shared plain response-space contract for rendering and integrity checks."""
import re
from docx.oxml.ns import qn
from .docx_helpers import node_bookmark
from .writing_grid_capacity import assert_capacity, capacity, grid_caption, owned_caption

NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

# A labelled rule counts as a long answer only when its underscore segment is a real
# write line, not an inline short blank such as ``请画出函数图象：____``.
MIN_LABELED_RULE = 12
_RULE_ONLY = re.compile(r'^[_＿─—]{3,}$')
_LABELED_RULE = re.compile(r'^(?P<label>.{1,48}?)\s*(?P<rule>[_＿─—]{3,})\s*$')
_ANSWER_AREA = re.compile(r'^(?:作答区|答题区|作答区域)\s*[:：]?')


def _split_answer_line(line):
    """Classify one answer-space line as ``('rule', None)``, ``('labeled_rule', label)``,
    ``('label', label)``, or ``(None, None)`` for inline/ambiguous prose."""
    value = line.strip()
    if not value:
        return (None, None)
    if _RULE_ONLY.match(value):
        return ('rule', None)
    match = _LABELED_RULE.match(value)
    if match and len(match.group('rule')) >= MIN_LABELED_RULE:
        return ('labeled_rule', match.group('label').rstrip())
    if re.search(r'[:：]$', value):
        return ('label', value.rstrip())
    return (None, None)


def long_answer_rows(node):
    """Write-line plan for a labelled long answer, or ``None`` for inline/short blanks.

    Returns ``[{'label': str | None, 'rule': bool}, ...]``, one entry per writable line. A
    label-only line attaches to the following rule line; consecutive label-only lines each
    keep their own row. The generic ``作答区`` marker and nodes without a rule line stay on
    the caller's blank/inline path and return ``None``.
    """
    if _ANSWER_AREA.match((node.get('text') or '').lstrip()):
        return None
    parsed = []
    for line in (node.get('text') or '').split('\n'):
        kind, label = _split_answer_line(line)
        if kind is None and line.strip():
            return None
        if kind is not None:
            parsed.append((kind, label))
    rows, pending = [], None
    for kind, label in parsed:
        if kind == 'rule':
            rows.append({'label': pending, 'rule': True})
            pending = None
        elif kind == 'labeled_rule':
            rows.append({'label': label, 'rule': True})
        else:
            if pending is not None:
                rows.append({'label': pending, 'rule': False})
            pending = label
    if pending is not None:
        rows.append({'label': pending, 'rule': False})
    if not rows or not any(row['rule'] for row in rows):
        return None
    return rows


def blank_space_rows(node):
    if node.get('kind', 'answer_space') != 'answer_space':
        return None
    text = node.get('text') or ''
    # Only an optional standalone label plus rule-only lines are presentation.
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and re.fullmatch(r'(?:作答区|答题区|作答区域)\s*[:：]?', lines[0]):
        lines = lines[1:]
    if any(not re.fullmatch(r'[_＿─—]{3,}', line) for line in lines):
        return None
    return max(3, len(lines))


def assert_blank_spaces(root, content, grid_bound=None):
    grid_bound = grid_bound or {}
    for node in content['nodes']:
        rows = blank_space_rows(node)
        if rows is None:
            continue
        marks = root.xpath('//w:bookmarkStart[@w:name=$name]', namespaces=NS,
                           name=node_bookmark(node['node_id']))
        if len(marks) != 1:
            raise ValueError('作答留白书签缺失或重复：' + node['node_id'])
        if _assert_owned_grid(root, node['node_id'], marks[0], rows):
            continue
        if node['node_id'] in grid_bound:
            _assert_grid_space(root, node, marks[0], grid_bound[node['node_id']])
            continue
        paragraphs = marks[0].xpath('ancestor::w:p[1]', namespaces=NS)
        paragraph = paragraphs[0] if paragraphs else None
        for index in range(rows):
            if paragraph is None or paragraph.tag != '{' + NS['w'] + '}p':
                raise ValueError('作答留白行数不足：' + node['node_id'])
            occupied = paragraph.xpath('.//w:drawing | .//w:pict | .//w:vanish | ./w:pPr/w:pBdr',
                                       namespaces=NS)
            texts = [(item.text or '').strip() for item in paragraph.xpath('.//w:t', namespaces=NS)]
            rule_line = bool(texts) and all(re.fullmatch(r'[_＿─—-]{3,}', item) for item in texts)
            if occupied or (texts and not rule_line):
                raise ValueError('作答留白被文字、图形或横线占用：' + node['node_id'])
            spacing = paragraph.find('w:pPr/w:spacing', NS)
            if spacing is None or spacing.get('{' + NS['w'] + '}lineRule') != 'exact' or int(spacing.get('{' + NS['w'] + '}line', '0')) < 360:
                raise ValueError('作答留白高度不足：' + node['node_id'])
            if index and paragraph.xpath('.//w:bookmarkStart', namespaces=NS):
                raise ValueError('作答留白跨入其他节点：' + node['node_id'])
            paragraph = paragraph.getnext()


def _assert_owned_grid(root, node_id, mark, required_rows):
    caption = owned_caption(node_bookmark(node_id))
    tables = [table for table in root.iter(qn('w:tbl')) if grid_caption(table) == caption]
    if not tables:
        return False
    ancestors = mark.xpath('ancestor::w:tbl[1]', namespaces=NS)
    if ancestors != tables[:1] or tables[0].getparent().tag != qn('w:body'):
        raise ValueError('作文作答书签未落在对应的模板格表：' + node_id)
    if any(first.getnext() is not second for first, second in zip(tables, tables[1:])):
        raise ValueError('作答作文格不连续：' + node_id)
    for table in tables:
        if any(text.strip() for text in table.xpath('.//w:t/text()', namespaces=NS)) or table.xpath(
                './/w:drawing | .//w:pict | .//w:vanish | .//w:object | ./w:tblPr/w:tblpPr', namespaces=NS):
            raise ValueError('作答作文格被文字或图形占用：' + node_id)
    assert_capacity(node_id, *capacity(tables), required_rows)
    return True


def _assert_grid_space(root, node, mark, info):
    """A response need bound to the template writing grid occupies that grid once."""
    tables = mark.xpath('ancestor::w:tbl[1]', namespaces=NS)
    if not tables:
        raise ValueError('作文作答书签未落在模板格表：' + node['node_id'])
    table = tables[0]
    rows = len(table.xpath('.//w:tr', namespaces=NS))
    columns = len(table.xpath('.//w:gridCol', namespaces=NS))
    total, current = 0, table
    while current is not None:
        if current.tag != '{' + NS['w'] + '}tbl':
            current = current.getprevious()
            continue
        total += len(current.xpath('.//w:tr', namespaces=NS)) * len(
            current.xpath('.//w:gridCol', namespaces=NS))
        current = current.getprevious()
    current = table.getnext()
    while current is not None:
        if current.tag != '{' + NS['w'] + '}tbl':
            break
        total += len(current.xpath('.//w:tr', namespaces=NS)) * len(
            current.xpath('.//w:gridCol', namespaces=NS))
        current = current.getnext()
    assert_capacity(node['node_id'], rows, total, info['required_rows'])
