"""Normalize LibreOffice .doc->.docx margin/rotated sidebar textbox anchor coordinates."""
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from docx.oxml.ns import qn
from lxml import etree as ET

WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
WPS = 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape'
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'
TWIP_TO_EMU = 635


def _int_attr(el, attr, default=0):
    try:
        return int(el.get(attr)) if el is not None and el.get(attr) is not None else default
    except ValueError:
        return default


def _int_text(el, default=None):
    try:
        return int(el.text.strip()) if el is not None and el.text else default
    except ValueError:
        return default


def _drop_mc_fallback(anchor):
    parent = anchor.getparent()
    while parent is not None and parent.tag != f'{{{MC}}}AlternateContent':
        parent = parent.getparent()
    if parent is None:
        return
    fallback = parent.find(f'{{{MC}}}Fallback')
    if fallback is not None:
        parent.remove(fallback)


def _fix_rotated_offpage_textbox(anchor, margin_left, margin_top, page_h):
    ext = anchor.find(f'{{{WP}}}extent')
    pos_h_el = anchor.find(f'{{{WP}}}positionH')
    pos_v_el = anchor.find(f'{{{WP}}}positionV')
    xfrm = anchor.find(f'.//{{{A}}}xfrm')
    if ext is None or pos_h_el is None or pos_v_el is None or xfrm is None:
        return False
    rot = _int_attr(xfrm, 'rot', 0) % 21600000
    cx, cy = _int_attr(ext, 'cx', 0), _int_attr(ext, 'cy', 0)
    if rot not in (5400000, 16200000) or cx <= cy:
        return False
    off_h = pos_h_el.find(f'{{{WP}}}posOffset')
    off_v = pos_v_el.find(f'{{{WP}}}posOffset')
    pos_h, pos_v = _int_text(off_h), _int_text(off_v)
    if pos_h is None or pos_v is None:
        return False
    half = (cx - cy) // 2
    if pos_v - half >= -margin_top:
        return False
    visual_left = (margin_left if pos_h_el.get('relativeFrom') == 'column' else 0) + pos_h + half
    pos_h_el.set('relativeFrom', 'page')
    off_h.text = str(max(91440, visual_left))
    pos_v_el.set('relativeFrom', 'page')
    off_v.text = str(max(91440, (page_h - cx) // 2 if page_h > cx else margin_top))
    ext.set('cx', str(cy))
    ext.set('cy', str(cx))
    xfrm.attrib.pop('rot', None)
    inner_ext = xfrm.find(f'{{{A}}}ext')
    if inner_ext is not None:
        inner_ext.set('cx', str(cy))
        inner_ext.set('cy', str(cx))
    wsp = anchor.find(f'.//{{{WPS}}}wsp')
    if wsp is not None:
        body_pr = wsp.find(f'{{{WPS}}}bodyPr')
        if body_pr is None:
            body_pr = ET.SubElement(wsp, f'{{{WPS}}}bodyPr')
        body_pr.set('vert', 'vert270' if rot == 16200000 else 'vert')
    _drop_mc_fallback(anchor)
    return True


def _fix_negative_column_anchor(anchor, margin_left, margin_top):
    pos_h_el = anchor.find(f'{{{WP}}}positionH')
    pos_v_el = anchor.find(f'{{{WP}}}positionV')
    if pos_h_el is None or pos_h_el.get('relativeFrom') != 'column':
        return False
    off_h = pos_h_el.find(f'{{{WP}}}posOffset')
    pos_h = _int_text(off_h)
    if pos_h is None or pos_h >= 0:
        return False
    pos_h_el.set('relativeFrom', 'page')
    off_h.text = str(max(91440, margin_left + pos_h))
    if pos_v_el is not None and pos_v_el.get('relativeFrom') == 'paragraph':
        off_v = pos_v_el.find(f'{{{WP}}}posOffset')
        pos_v = _int_text(off_v)
        if pos_v is not None and pos_v < 0:
            pos_v_el.set('relativeFrom', 'page')
            off_v.text = str(max(91440, margin_top + pos_v))
    _drop_mc_fallback(anchor)
    return True


def normalize_legacy_doc_anchors(docx_bytes):
    """Fix LibreOffice .doc->.docx rotated off-page textboxes and negative column anchors."""
    with ZipFile(BytesIO(docx_bytes)) as src:
        names = src.namelist()
        if 'word/document.xml' not in names:
            return docx_bytes
        xml_bytes = src.read('word/document.xml')
        root = ET.fromstring(xml_bytes)
        body = root.find(qn('w:body'))
        sect = body.find(qn('w:sectPr')) if body is not None else None
        pg_mar = sect.find(qn('w:pgMar')) if sect is not None else None
        pg_sz = sect.find(qn('w:pgSz')) if sect is not None else None
        margin_left = _int_attr(pg_mar, qn('w:left'), 1440) * TWIP_TO_EMU
        margin_top = _int_attr(pg_mar, qn('w:top'), 1440) * TWIP_TO_EMU
        page_h = _int_attr(pg_sz, qn('w:h'), 16838) * TWIP_TO_EMU
        changed = False
        for anchor in root.iter(f'{{{WP}}}anchor'):
            if _fix_rotated_offpage_textbox(anchor, margin_left, margin_top, page_h):
                changed = True
            elif _fix_negative_column_anchor(anchor, margin_left, margin_top):
                changed = True
        if not changed:
            return docx_bytes
        ET.cleanup_namespaces(root, keep_ns_prefixes=[p for p in root.nsmap if p])
        updated_xml = ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
        out = BytesIO()
        with ZipFile(out, 'w', ZIP_DEFLATED) as dst:
            for name in names:
                dst.writestr(name, updated_xml if name == 'word/document.xml' else src.read(name))
        return out.getvalue()
