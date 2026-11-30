"""Bind one large writing need to the template's own writing grid, once."""
from docx.oxml.ns import qn

from ..inventory import own_text
from services.draft_first.writing_grid_capacity import (CELLS_PER_LINE, MIN_COLUMNS, MIN_ROWS,
                                                        assert_capacity as require_capacity)

LARGE_ROWS = 10


def grid_groups(frame):
    """Consecutive wide, tall tables form one writing area; separate areas stay separate."""
    groups, current = [], []
    for element in frame:
        if element.tag != qn('w:tbl'):
            if current:
                groups.append(current)
                current = []
            continue
        columns = len(list(element.iter(qn('w:gridCol'))))
        rows = len(list(element.iter(qn('w:tr'))))
        if columns >= MIN_COLUMNS and rows >= MIN_ROWS:
            current.append(element)
        elif current:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def large_spaces(content):
    from services.draft_first.blank_space_contract import blank_space_rows
    spaces = [node for node in content['nodes'] if node['kind'] == 'answer_space'
              and (blank_space_rows(node) or 0) >= LARGE_ROWS]
    return spaces


def _first_cell_paragraph(table):
    for row in table.iter(qn('w:tr')):
        for cell in row.iter(qn('w:tc')):
            paragraphs = list(cell.iter(qn('w:p')))
            for paragraph in paragraphs:
                if not own_text(paragraph).strip():
                    return paragraph
            if paragraphs:
                return paragraphs[0]
    return None


def _extend(group, required_rows, required_cells):
    """Insufficient writing grids grow along the original row style, never by shrinking text."""
    rows = sum(len(list(item.iter(qn('w:tr')))) for item in group)
    columns = min(len(list(item.iter(qn('w:gridCol')))) for item in group)
    capacity = rows * columns
    while rows < required_rows or capacity < required_cells:
        last = group[-1]
        last_row = list(last.iter(qn('w:tr')))[-1]
        from copy import deepcopy
        last.append(deepcopy(last_row))
        rows += 1
        capacity = rows * columns
    return rows, columns


def bind(document, content, frame):
    """Place each large response bookmark into its own writing grid group."""
    from services.draft_first.blank_space_contract import blank_space_rows
    from services.draft_first.node_bookmarks import add_bookmark
    groups = grid_groups(frame)
    bound = {}
    for node, group in zip(large_spaces(content), groups):
        required = blank_space_rows(node) or 0
        rows, columns = _extend(group, required, required * CELLS_PER_LINE)
        table = group[0]
        paragraph = _first_cell_paragraph(table)
        if paragraph is None:
            continue
        add_bookmark(paragraph, node['node_id'])
        from services.draft_first.render_claims import claim_node
        claim_node(document, node['node_id'], 'writing_grid')
        bound[node['node_id']] = {'rows': rows, 'columns': columns, 'required_rows': required,
                                  'capacity': rows * columns}
    return bound


def assert_capacity(bound):
    """A bound writing need must still satisfy its own row and cell requirements."""
    for node_id, info in bound.items():
        require_capacity(node_id, info['rows'], info['capacity'], info['required_rows'])
    return bound
