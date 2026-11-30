"""Keep one mapped template writing area in the public Word package."""
from copy import deepcopy
from math import ceil
import re

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

from .docx_helpers import node_bookmark
from .template_bookmarks import MARKER, mark_node
from .writing_grid_capacity import (CELLS_PER_LINE, MIN_COLUMNS, MIN_ROWS, capacity,
                                    grid_columns, owned_caption, writable_rows)


def answer_groups(blocks, plan):
    """An adjacent empty grid of the same structure may continue the mapped frame."""
    ids = list(blocks)
    roles = {entry['block_id']: entry['role'] for entry in plan['source_blocks']}
    groups = {}
    for mapping in plan.get('answer_frames', []):
        anchor = mapping['block_id']
        group = [blocks[anchor]]
        columns = grid_columns(group[0])
        if columns >= MIN_COLUMNS and len(group[0].findall(qn('w:tr'))) >= MIN_ROWS:
            for identity in ids[ids.index(anchor) + 1:]:
                candidate = blocks[identity]
                if roles[identity] != 'replaced_content' or not _continuation(candidate, columns):
                    break
                group.append(candidate)
        groups[mapping['node_id']] = group
    return groups


def _continuation(table, columns):
    return (table.tag == qn('w:tbl') and grid_columns(table) == columns
            and len(table.findall(qn('w:tr'))) >= MIN_ROWS and _safe_grid(table))


def _safe_grid(table):
    rejected = {'drawing', 'pict', 'object', 'altChunk', 'dataBinding', 'sdt',
                'instrText', 'fldSimple', 'fldChar', 'vanish', 'webHidden',
                'ins', 'del', 'moveFrom', 'moveTo', 'sectPr'}
    if any(element.tag.rsplit('}', 1)[-1] in rejected or MARKER in element.attrib
           or element.tag == qn('w:tbl') and element is not table for element in table.iter()):
        return False
    return all(re.fullmatch(r'[\s\d（）()字]*', text.text or '') for text in table.iter(qn('w:t')))


def render_blank_grid(document, node, source_group, required_rows):
    if not all(_safe_grid(table) for table in source_group):
        raise ValueError('作文格含暂不支持的对象或源题目文字：' + node['node_id'])
    group = deepcopy(source_group)
    tables = document.element.body
    caption = owned_caption(node_bookmark(node['node_id']))
    for table in group:
        _prepare_table(document, table, caption)
        tables.insert(len(tables) - 1, table)
    rows, cells = capacity(group)
    last = group[-1]
    prototype = writable_rows(last)[-1]
    columns = len(prototype.findall(qn('w:tc')))
    if not columns:
        raise ValueError('作文格没有可写单元格：' + node['node_id'])
    additional = max(required_rows - rows, ceil((required_rows * CELLS_PER_LINE - cells) / columns))
    for _ in range(additional):
        last.append(deepcopy(prototype))
    paragraph = next(group[0].iter(qn('w:p')), None)
    if paragraph is None:
        raise ValueError('作文格没有可绑定的作答段落：' + node['node_id'])
    mark_node(paragraph, node['node_id'])
    return True


def _prepare_table(document, table, caption):
    properties = table.find(qn('w:tblPr'))
    if properties is None:
        properties = OxmlElement('w:tblPr')
        table.insert(0, properties)
    # Page-anchored source grids can overlap the new stem or another grid when
    # relocated. Keep the template rows, borders and cell styles in document flow.
    for prop in list(properties):
        if prop.tag in {qn('w:tblpPr'), qn('w:tblOverlap'), qn('w:tblCaption'), qn('w:tblDescription')}:
            properties.remove(prop)
    label = OxmlElement('w:tblCaption')
    label.set(qn('w:val'), caption)
    properties.append(label)
    for paragraph in table.iter(qn('w:p')):
        for child in list(paragraph):
            if child.tag != qn('w:pPr'):
                paragraph.remove(child)
        formatting = Paragraph(paragraph, document).paragraph_format
        formatting.space_before = Pt(0)
        formatting.space_after = Pt(0)
        formatting.line_spacing = Pt(1)
        props = paragraph.get_or_add_pPr()
        snap = props.find(qn('w:snapToGrid'))
        if snap is None:
            snap = OxmlElement('w:snapToGrid')
            props.append(snap)
        snap.set(qn('w:val'), '0')
