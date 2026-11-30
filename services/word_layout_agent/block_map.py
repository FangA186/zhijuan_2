"""Build stable block maps and frozen-template fingerprints from a working .docx."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from docx.oxml.ns import qn
from lxml import etree as ET

from services.draft_first.docx_helpers import node_bookmark

A_BLIP = '{http://schemas.openxmlformats.org/drawingml/2006/main}blip'


def _bool_flag(ppr, local_name):
    if ppr is None:
        return False
    el = ppr.find(qn(f'w:{local_name}'))
    if el is None:
        return False
    val = (el.get(qn('w:val')) or '1').strip().lower()
    return val not in {'0', 'false', 'off'}


def _int_val(el, attr):
    if el is None or el.get(attr) is None:
        return None
    try:
        return int(el.get(attr))
    except ValueError:
        return None


def _paragraph_props(el):
    ppr = el.find(qn('w:pPr'))
    ind = ppr.find(qn('w:ind')) if ppr is not None else None
    spc = ppr.find(qn('w:spacing')) if ppr is not None else None
    jc = ppr.find(qn('w:jc')) if ppr is not None else None
    rpr = ppr.find(qn('w:rPr')) if ppr is not None else None
    first_r = next((r for r in el.findall(qn('w:r')) if ''.join(t.text or '' for t in r.findall(qn('w:t'))).strip()), None)
    run_rpr = first_r.find(qn('w:rPr')) if first_r is not None else rpr
    sz = _int_val(run_rpr.find(qn('w:sz')) if run_rpr is not None else None, qn('w:val'))
    if sz is None and rpr is not None:
        sz = _int_val(rpr.find(qn('w:sz')), qn('w:val'))
    bold = _bool_flag(run_rpr, 'b') or _bool_flag(rpr, 'b')
    left_tw = _int_val(ind, qn('w:left'))
    fl_tw = _int_val(ind, qn('w:firstLine'))
    fl_ch = _int_val(ind, qn('w:firstLineChars'))
    before_tw = _int_val(spc, qn('w:before'))
    after_tw = _int_val(spc, qn('w:after'))
    line = _int_val(spc, qn('w:line'))
    line_rule = spc.get(qn('w:lineRule')) if spc is not None else None
    has_col_br = any(br.get(qn('w:type')) == 'column' for br in el.iter(qn('w:br')))
    return {
        'font_size_pt': round(sz / 2.0, 1) if sz is not None else None,
        'bold': bold,
        'alignment': jc.get(qn('w:val')) if jc is not None else None,
        'indent': {'left_pt': round(left_tw / 20.0, 1) if left_tw is not None else None,
                   'first_line_pt': round(fl_tw / 20.0, 1) if fl_tw is not None else None,
                   'first_line_chars': round(fl_ch / 100.0, 2) if fl_ch is not None else None},
        'spacing': {'before_pt': round(before_tw / 20.0, 1) if before_tw is not None else None,
                    'after_pt': round(after_tw / 20.0, 1) if after_tw is not None else None,
                    'line': line, 'line_rule': line_rule},
        'keep_next': _bool_flag(ppr, 'keepNext'),
        'keep_lines': _bool_flag(ppr, 'keepLines'),
        'page_break_before': _bool_flag(ppr, 'pageBreakBefore'),
        'has_column_break': has_col_br,
    }


def _block_text(el):
    if el.tag == qn('w:p'):
        parts = [
            ''.join(t.text or '' for t in r.findall(qn('w:t')))
            for r in el.findall(qn('w:r'))
            if r.find(qn('w:drawing')) is None and r.find(qn('w:pict')) is None
        ]
        direct = ' '.join(p.strip() for p in parts if p.strip()).strip()
        if direct:
            return direct
    return ' '.join(t.text or '' for t in el.iter(qn('w:t'))).strip()


def _block_fingerprint(el):
    text = ''.join(t.text or '' for t in el.iter(qn('w:t')))
    blips = len(list(el.iter(A_BLIP)))
    rows = len(list(el.iter(qn('w:tr'))))
    return sha256(f'{el.tag}|{rows}|{blips}|{text}'.encode('utf-8')).hexdigest()[:20]


def build_block_map(docx_bytes, content=None, *, frozen_ids=None):
    """Return structured block list and section geometry for a .docx package."""
    with ZipFile(BytesIO(docx_bytes)) as pkg:
        root = ET.fromstring(pkg.read('word/document.xml'))
    body = root.find(qn('w:body'))
    children = [el for el in body if el.tag != qn('w:sectPr')] if body is not None else []
    by_mark = {node_bookmark(n['node_id']): n['node_id'] for n in (content or {}).get('nodes') or []}
    first_gen = next((i for i, el in enumerate(children)
                      if any(b.get(qn('w:name')) in by_mark for b in el.iter(qn('w:bookmarkStart')))), None)
    last_gen = next((i for i in range(len(children) - 1, -1, -1)
                     if any(b.get(qn('w:name')) in by_mark for b in children[i].iter(qn('w:bookmarkStart')))), None)
    frozen_set = set(frozen_ids or ())
    blocks = []
    for idx, el in enumerate(children):
        bid = f'B{idx:03d}'
        is_tbl = el.tag == qn('w:tbl')
        marks = [b.get(qn('w:name')) for b in el.iter(qn('w:bookmarkStart')) if b.get(qn('w:name')) in by_mark]
        node_ids = [by_mark[m] for m in marks]
        if bid in frozen_set:
            zone = 'FROZEN_TEMPLATE'
        elif node_ids or (first_gen is not None and last_gen is not None and first_gen <= idx <= last_gen):
            zone = 'GENERATED_NODE'
        elif first_gen is not None and idx < first_gen:
            zone = 'HEADER_FRAME'
        elif last_gen is not None and idx > last_gen and _block_text(el):
            zone = 'FROZEN_TEMPLATE'
        else:
            zone = 'HEADER_FRAME'
        entry = {
            'block_id': bid, 'index': idx, 'tag': 'table' if is_tbl else 'paragraph',
            'zone': zone, 'node_ids': node_ids, 'text_preview': _block_text(el)[:120],
            'has_drawing': el.find('.//' + qn('w:drawing')) is not None,
            'image_count': len(list(el.iter(A_BLIP))),
        }
        if is_tbl:
            entry['table_rows'] = len(list(el.iter(qn('w:tr'))))
            entry['table_cols'] = len(list(el.iter(qn('w:gridCol'))))
        else:
            entry.update(_paragraph_props(el))
        blocks.append(entry)
    sect = body.find(qn('w:sectPr')) if body is not None else None
    cols = sect.find(qn('w:cols')) if sect is not None else None
    pg_sz = sect.find(qn('w:pgSz')) if sect is not None else None
    pg_mar = sect.find(qn('w:pgMar')) if sect is not None else None
    return {
        'block_count': len(blocks),
        'geometry': {
            'columns': _int_val(cols, qn('w:num')) or 1,
            'width_twips': _int_val(pg_sz, qn('w:w')),
            'height_twips': _int_val(pg_sz, qn('w:h')),
            'orientation': pg_sz.get(qn('w:orient')) if pg_sz is not None else 'portrait',
            'margin_left_twips': _int_val(pg_mar, qn('w:left')),
            'margin_top_twips': _int_val(pg_mar, qn('w:top')),
        },
        'blocks': blocks,
    }


def frozen_block_hashes(docx_bytes, frozen_ids):
    """Return content+image fingerprints for all frozen template blocks."""
    wanted = set(frozen_ids or ())
    if not wanted:
        return {}
    with ZipFile(BytesIO(docx_bytes)) as pkg:
        root = ET.fromstring(pkg.read('word/document.xml'))
    body = root.find(qn('w:body'))
    children = [el for el in body if el.tag != qn('w:sectPr')] if body is not None else []
    result = {}
    for idx, el in enumerate(children):
        bid = f'B{idx:03d}'
        if bid in wanted:
            result[bid] = _block_fingerprint(el)
    return result
