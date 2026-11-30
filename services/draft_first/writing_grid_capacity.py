"""Measure the actual writable rows and cells of a serialized Word grid."""
from docx.oxml.ns import qn

CELLS_PER_LINE = 20
MIN_COLUMNS = 8
MIN_ROWS = 8
GRID_CAPTION = 'draft-public-writing-grid'


def grid_columns(table):
    return len(table.findall(qn('w:tblGrid') + '/' + qn('w:gridCol')))


def row_height(row):
    properties = row.find(qn('w:trPr'))
    height = properties.find(qn('w:trHeight')) if properties is not None else None
    return int(height.get(qn('w:val'), '0')) if height is not None else 0


def writable_rows(table):
    rows = table.findall(qn('w:tr'))
    heights = [row_height(row) for row in rows]
    regular = max(heights, default=0)
    # Native manuscript grids can alternate tall writing rows with thin gutters.
    return [row for row, height in zip(rows, heights, strict=True)
            if not height or height * 5 >= regular * 3]


def capacity(tables):
    rows = [row for table in tables for row in writable_rows(table)]
    return len(rows), sum(len(row.findall(qn('w:tc'))) for row in rows)


def assert_capacity(node_id, rows, cells, required_rows):
    if rows < required_rows:
        raise ValueError('作文格行数不足以容纳初稿书写需求：' + node_id)
    if cells < required_rows * CELLS_PER_LINE:
        raise ValueError('作文格总可写格数不足以容纳初稿书写需求：' + node_id)


def grid_caption(table):
    props = table.find(qn('w:tblPr'))
    caption = props.find(qn('w:tblCaption')) if props is not None else None
    return caption.get(qn('w:val'), '') if caption is not None else ''


def owned_caption(bookmark):
    return GRID_CAPTION + ':' + bookmark
