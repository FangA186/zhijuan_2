"""Low-level OOXML helpers for package rewrite, table sizing, and margin-box anchors."""
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import etree as ET

WP_NS = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
A_BLIP = '{http://schemas.openxmlformats.org/drawingml/2006/main}blip'
EMU_PER_MM = 36000


def load_doc_root(docx_bytes):
    with ZipFile(BytesIO(docx_bytes)) as pkg:
        return ET.fromstring(pkg.read('word/document.xml'))


def save_doc_root(docx_bytes, root):
    xml = ET.tostring(root, xml_declaration=True, encoding='UTF-8', standalone='yes')
    buf = BytesIO()
    with ZipFile(BytesIO(docx_bytes)) as src, ZipFile(buf, 'w', ZIP_DEFLATED) as dst:
        for item in src.infolist():
            dst.writestr(item, xml if item.filename == 'word/document.xml' else src.read(item.filename))
    return buf.getvalue()


def body_children(root):
    body = root.find(qn('w:body'))
    return [el for el in body if el.tag != qn('w:sectPr')] if body is not None else []


def ensure_child(parent, tag_name):
    child = parent.find(qn(tag_name))
    if child is None:
        child = OxmlElement(tag_name)
        parent.append(child)
    return child


def ensure_ppr(p):
    ppr = p.find(qn('w:pPr'))
    if ppr is None:
        ppr = OxmlElement('w:pPr')
        p.insert(0, ppr)
    return ppr


def ensure_rpr(r):
    rpr = r.find(qn('w:rPr'))
    if rpr is None:
        rpr = OxmlElement('w:rPr')
        r.insert(0, rpr)
    return rpr


def set_bool_prop(ppr, tag_name, enabled):
    el = ppr.find(qn(tag_name))
    if enabled:
        if el is None:
            el = OxmlElement(tag_name)
            ppr.append(el)
        if qn('w:val') in el.attrib:
            del el.attrib[qn('w:val')]
    elif el is not None:
        ppr.remove(el)


def has_image(el):
    return el.find('.//' + A_BLIP) is not None


def _page_content_twips(root):
    body = root.find(qn('w:body'))
    sect = body.find(qn('w:sectPr')) if body is not None else None
    pg_sz = sect.find(qn('w:pgSz')) if sect is not None else None
    pg_mar = sect.find(qn('w:pgMar')) if sect is not None else None
    w = int(pg_sz.get(qn('w:w'))) if pg_sz is not None and pg_sz.get(qn('w:w')) else 11906
    ml = int(pg_mar.get(qn('w:left'))) if pg_mar is not None and pg_mar.get(qn('w:left')) else 1020
    mr = int(pg_mar.get(qn('w:right'))) if pg_mar is not None and pg_mar.get(qn('w:right')) else 1020
    return max(2000, w - ml - mr)


def update_table_element(tbl, root, *, col_widths_pct=None, row_height_pt=None):
    changed = []
    if col_widths_pct is not None:
        pcts = [float(x) for x in col_widths_pct]
        if not pcts or any(x <= 0 for x in pcts) or not (95.0 <= sum(pcts) <= 105.0):
            raise ValueError('col_widths_pct 必须为正数且总和接近 100')
        total = _page_content_twips(root)
        grid = tbl.find(qn('w:tblGrid'))
        cols = grid.findall(qn('w:gridCol')) if grid is not None else []
        if cols and len(cols) != len(pcts):
            raise ValueError(f'表格实际列数为 {len(cols)}，与传入列宽数量 {len(pcts)} 不一致')
        widths = [max(360, int(round(total * p / sum(pcts)))) for p in pcts]
        for col, width in zip(cols, widths):
            col.set(qn('w:w'), str(width))
        for tr in tbl.findall(qn('w:tr')):
            cells = tr.findall(qn('w:tc'))
            if len(cells) == len(widths):
                for tc, width in zip(cells, widths):
                    tcpr = ensure_child(tc, 'w:tcPr')
                    tcw = ensure_child(tcpr, 'w:tcW')
                    tcw.set(qn('w:w'), str(width))
                    tcw.set(qn('w:type'), 'dxa')
        changed.append('col_widths_pct')
    if row_height_pt is not None:
        pt = float(row_height_pt)
        if not (10.0 <= pt <= 120.0):
            raise ValueError('row_height_pt 必须在 10~120 pt 之间')
        twips = str(int(round(pt * 20)))
        for tr in tbl.findall(qn('w:tr')):
            trpr = ensure_child(tr, 'w:trPr')
            trh = ensure_child(trpr, 'w:trHeight')
            trh.set(qn('w:val'), twips)
            trh.set(qn('w:hRule'), 'atLeast')
        changed.append('row_height_pt')
    return changed


def update_anchor_offsets(el, *, anchor_offset_x_mm=None, anchor_offset_y_mm=None):
    anchors = el.findall(f'.//{{{WP_NS}}}anchor')
    if not anchors:
        raise ValueError('该块不包含浮动框/密封线锚点')
    changed = []
    for axis, val, tag in (
        ('x', anchor_offset_x_mm, 'positionH'),
        ('y', anchor_offset_y_mm, 'positionV'),
    ):
        if val is None:
            continue
        mm = float(val)
        if not (0.0 <= mm <= 380.0):
            raise ValueError(f'anchor_offset_{axis}_mm 必须在 0~380 mm 之间')
        emu = str(int(round(mm * EMU_PER_MM)))
        for anchor in anchors:
            pos = anchor.find(f'{{{WP_NS}}}{tag}')
            if pos is None:
                continue
            pos.set('relativeFrom', 'page')
            off = pos.find(f'{{{WP_NS}}}posOffset')
            if off is not None:
                off.text = emu
        changed.append(f'anchor_offset_{axis}_mm')
    return changed
