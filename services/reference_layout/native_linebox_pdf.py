"""Exact PDF URI anchors and conservative single-flow text linebox measurements."""
from collections import defaultdict
from io import BytesIO
import math
import re
from PIL import ImageChops
from pypdf import PdfReader
import pypdfium2 as pdfium
from .native_linebox_probe import PREFIX


def unchanged_probe(baseline, probe):
    left, right = pdfium.PdfDocument(baseline), pdfium.PdfDocument(probe)
    try:
        if len(left) != len(right): raise ValueError('NATIVE_LINEBOX_PROBE_PAGE_CHANGED')
        for index in range(len(left)):
            a, b = left[index], right[index]
            if a.get_size() != b.get_size(): raise ValueError('NATIVE_LINEBOX_PROBE_GEOMETRY_CHANGED')
            at, bt = a.get_textpage(), b.get_textpage()
            try:
                if ''.join(at.get_text_range().split()) != ''.join(bt.get_text_range().split()):
                    raise ValueError('NATIVE_LINEBOX_PROBE_TEXT_CHANGED')
            finally:
                at.close(); bt.close()
            ar = a.render(scale=1).to_pil().convert('RGB')
            br = b.render(scale=1).to_pil().convert('RGB')
            if ImageChops.difference(ar, br).getbbox() is not None:
                raise ValueError('NATIVE_LINEBOX_PROBE_INK_CHANGED')
            if sum(obj.type == 3 for obj in a.get_objects()) != sum(obj.type == 3 for obj in b.get_objects()):
                raise ValueError('NATIVE_LINEBOX_PROBE_IMAGES_CHANGED')
            a.close(); b.close()
    finally:
        left.close(); right.close()


def measured_lineboxes(pdf, allowed_ids, columns, exact_line_heights=None):
    grouped, seen = defaultdict(list), set()
    reader = PdfReader(BytesIO(pdf))
    for page_index, page in enumerate(reader.pages):
        for reference in page.get('/Annots', []):
            item = reference.get_object(); action = item.get('/A')
            uri = action.get('/URI') if action else None
            if not isinstance(uri, str) or not uri.startswith(PREFIX): continue
            pid = uri[len(PREFIX):]
            if not re.fullmatch(r'xml-p[1-9][0-9]*', pid) or pid not in allowed_ids:
                raise ValueError('NATIVE_LINEBOX_PROBE_ANCHOR_INVALID')
            rect = tuple(float(value) for value in item.get('/Rect', []))
            if (len(rect) != 4 or not all(math.isfinite(v) for v in rect)
                    or rect[2] <= rect[0] or rect[3] <= rect[1]):
                raise ValueError('NATIVE_LINEBOX_PROBE_RECT_INVALID')
            identity = (pid, page_index, rect)
            if identity in seen: raise ValueError('NATIVE_LINEBOX_PROBE_RECT_DUPLICATE')
            seen.add(identity)
            page_columns = columns[page_index % 2] if isinstance(columns, dict) else columns
            matches = [index for index, (a, b) in enumerate(page_columns) if rect[0] >= a - 1 and rect[2] <= b + 1]
            grouped[pid].append((page_index, matches[0] if len(matches) == 1 else None, rect))
    result = {}
    for pid, entries in grouped.items():
        flows = {(page, col) for page, col, _ in entries}
        if len(flows) != 1 or any(col is None for _, col in flows):
            result[pid] = {'reason': 'CROSS_PAGE_OR_COLUMN'}; continue
        from .native_linebox_grid import grid_lineboxes
        frame = grid_lineboxes([rect for _, _, rect in entries], (exact_line_heights or {}).get(pid))
        page, column = next(iter(flows))
        result[pid] = {**frame, 'page': page, 'column': column}
    from .native_linebox_ink import check_glyph_frames
    return check_glyph_frames(pdf, grouped, result)
