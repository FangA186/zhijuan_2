"""Resolve off-page anchors in consecutive, structurally matching fixed tables."""
from itertools import groupby
from io import BytesIO
from zipfile import ZipFile

from docx.oxml.ns import qn
from lxml import etree as ET


def _number(node, name):
    raw = node.get(qn('w:' + name), '') if node is not None else ''
    return int(raw) if raw.removeprefix('-').isdecimal() else None


def _layout(table):
    if table.tag != qn('w:tbl'):
        return None
    pr = table.find(qn('w:tblPr'))
    if pr is None:
        return None
    anchor = pr.find(qn('w:tblpPr'))
    x = _number(anchor, 'tblpX')
    if x is None or anchor.get(qn('w:horzAnchor')) != 'page' or anchor.get(qn('w:tblpXSpec')):
        return None
    layout = pr.find(qn('w:tblLayout'))
    if layout is None or layout.get(qn('w:type')) != 'fixed':
        return None
    grid = table.findall(qn('w:tblGrid') + '/' + qn('w:gridCol'))
    widths = [_number(col, 'w') for col in grid]
    if len(grid) < 2 or any(width is None or width <= 0 for width in widths):
        return None
    total = pr.find(qn('w:tblW'))
    if total is None or total.get(qn('w:type')) != 'dxa' or _number(total, 'w') != sum(widths):
        return None
    # Grid offsets, auto/percent cell widths and incomplete rows need other geometry rules.
    rows = []
    for row in table.findall(qn('w:tr')):
        if any(row.find(qn('w:trPr') + '/' + qn('w:' + tag)) is not None
               for tag in ('gridBefore', 'gridAfter', 'wBefore', 'wAfter')):
            return None
        pos, cells = 0, []
        for cell in row.findall(qn('w:tc')):
            props = cell.find(qn('w:tcPr'))
            if props is None:
                return None
            span_node = props.find(qn('w:gridSpan'))
            span = 1 if span_node is None else _number(span_node, 'val')
            width = props.find(qn('w:tcW'))
            if not span or span < 1 or width is None or width.get(qn('w:type')) != 'dxa':
                return None
            if _number(width, 'w') != sum(widths[pos:pos + span]):
                return None
            cells.append((width, pos, pos + span))
            pos += span
        if pos != len(grid):
            return None
        rows.extend(cells)
    if not rows:
        return None
    style = pr.find(qn('w:tblStyle'))
    signature = (len(grid), style.get(qn('w:val')) if style is not None else None,
                 anchor.get(qn('w:vertAnchor')), anchor.get(qn('w:leftFromText')),
                 anchor.get(qn('w:rightFromText')))
    return signature, x, widths, grid, rows, total, anchor


def _repair(group, page):
    inside = [item for item in group if 0 <= item[1] <= page - sum(item[2])]
    outside = [item for item in group if item[1] >= page or item[1] + sum(item[2]) <= 0]
    if not outside or not inside or len(inside) + len(outside) != len(group):
        return False
    _, x, widths, *_ = inside[0]
    # Neighbours must agree on the anchor and widths up to native grid rounding.
    if any(item[1] != x or any(abs(a-b) > 2 for a, b in zip(item[2], widths)) for item in inside):
        return False
    # Different relative column proportions usually mean different table roles.
    for item in outside:
        scale = sum(item[2]) / sum(widths)
        if any(abs(a - b * scale) > 2 for a, b in zip(item[2], widths)):
            return False
    for _, _, _, grid, rows, total, anchor in group:
        anchor.set(qn('w:tblpX'), str(x))
        total.set(qn('w:w'), str(sum(widths)))
        for col, width in zip(grid, widths):
            col.set(qn('w:w'), str(width))
        for cell, start, end in rows:
            cell.set(qn('w:w'), str(sum(widths[start:end])))
    return True


def aligned_floating_tables(data):
    """Adjust only horizontal geometry in a validated student copy, section by section."""
    part = 'word/document.xml'
    with ZipFile(BytesIO(data)) as source:
        root = ET.fromstring(source.read(part))
        section, changed = [], False
        for block in root.find(qn('w:body')):
            sect = block if block.tag == qn('w:sectPr') else block.find(qn('w:pPr') + '/' + qn('w:sectPr'))
            section.append(_layout(block))
            if sect is None:
                continue
            page = _number(sect.find(qn('w:pgSz')), 'w')
            if page and page > 0:
                for key, matches in groupby(section, key=lambda item: item[0] if item else None):
                    if key is not None:
                        changed |= _repair(list(matches), page)
            section = []
        if not changed:
            return data
        result = BytesIO()
        with ZipFile(result, 'w') as output:
            for entry in source.infolist():
                output.writestr(entry, ET.tostring(root, encoding='UTF-8', xml_declaration=True)
                                if entry.filename == part else source.read(entry))
        return result.getvalue()
