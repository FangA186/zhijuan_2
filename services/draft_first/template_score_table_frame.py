"""Fill recognized source score-table slots without rebuilding their geometry."""
from copy import deepcopy

from docx.oxml.ns import qn

from .template_header_metadata import unit_text
from .word_inplace.inventory import own_text
from .word_inplace.render import set_paragraph_text

_HEADING = {'题号', '大题号', '题序'}
_TOTAL = {'总分', '合计', '总计'}
_SCOPE = {'作业内容', '考查内容', '考试范围', '考试内容', '测试范围', '单元'}
_ROW_LABELS = {'满分', '得分', '实得分', '等级', '批改人', '阅卷人', '评卷人', '复核人'}


def _cell_text(cell):
    return ''.join(own_text(paragraph) for paragraph in cell.findall(qn('w:p'))).strip()


def _number(points):
    return '' if points is None else f'{points / 100:g}'


def preserve_score_table(block, content, columns, scored):
    clone = deepcopy(block)
    rows = [row.findall(qn('w:tc')) for row in clone.findall(qn('w:tr'))]
    headings = [row for row in rows if row and _cell_text(row[0]) in _HEADING]
    if len(headings) != 1:
        return None
    header = headings[0]
    totals = [i for i, cell in enumerate(header) if _cell_text(cell) in _TOTAL]
    if len(totals) != 1 or totals[0] < len(columns) + 1:
        return None
    total = totals[0]
    max_rows = [row for row in rows if row and _cell_text(row[0]) == '满分']
    max_row = next((row for row in max_rows if len(row) == len(header)), [])
    filled = _frame_values(rows, header, max_row, total, content, columns, scored)
    for metadata in clone.xpath('./w:tblPr/w:tblCaption|./w:tblPr/w:tblDescription'):
        metadata.getparent().remove(metadata)
    for cell in clone.iter(qn('w:tc')):
        for index, paragraph in enumerate(cell.findall(qn('w:p'))):
            set_paragraph_text(paragraph, filled.get(cell, '') if index == 0 else '')
    return clone


def _frame_values(rows, header, max_row, total, content, columns, scored):
    filled = {header[0]: _cell_text(header[0]), header[total]: _cell_text(header[total])}
    for cell in header[total + 1:]:
        if _cell_text(cell) in _ROW_LABELS:
            filled[cell] = _cell_text(cell)
    for row in rows:
        if not row or row is header:
            continue
        label = _cell_text(row[0])
        if label in _SCOPE and len(row) == 2:
            filled.update({row[0]: label, row[1]: unit_text(content['title'])})
        elif label in _ROW_LABELS:
            filled[row[0]] = label
    maximum = sum(points for _, points in columns) if columns and all(
        points is not None for _, points in columns) else None
    for index, (label, points) in enumerate(columns, start=1):
        filled[header[index]] = label
        if scored and points is not None:
            if max_row:
                filled[max_row[index]] = _number(points)
            else:
                filled[header[index]] = f'{label}（{_number(points)}分）'
    if scored and maximum is not None:
        if max_row:
            filled[max_row[total]] = _number(maximum)
        else:
            filled[header[total]] += f'（{_number(maximum)}）'
    return filled
