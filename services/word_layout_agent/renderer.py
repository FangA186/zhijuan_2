"""Render working .docx pages with CJK fonts and compute mechanical layout telemetry."""
import base64
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from docx.oxml.ns import qn
from lxml import etree as ET


def _columns_count(docx_bytes):
    with ZipFile(BytesIO(docx_bytes)) as pkg:
        root = ET.fromstring(pkg.read('word/document.xml'))
    body = root.find(qn('w:body'))
    sect = body.find(qn('w:sectPr')) if body is not None else None
    cols = sect.find(qn('w:cols')) if sect is not None else None
    try:
        return max(1, int(cols.get(qn('w:num')))) if cols is not None and cols.get(qn('w:num')) else 1
    except ValueError:
        return 1


def _region_bottom_fill(gray_img, x0, x1, y0, y1):
    """Return fraction of vertical span occupied up to the lowest dark ink row."""
    crop = gray_img.crop((x0, y0, x1, y1))
    w, h = crop.size
    if w <= 0 or h <= 0:
        return 0.0
    pixels = crop.load()
    last_ink = -1
    step_x = max(1, w // 180)
    for y in range(h - 1, -1, -2):
        dark = 0
        for x in range(0, w, step_x):
            if pixels[x, y] < 235:
                dark += 1
                if dark >= 2:
                    last_ink = y
                    break
        if last_ink >= 0:
            break
    return round((last_ink + 1) / float(h), 3) if last_ink >= 0 else 0.0


def _page_telemetry(pil_image, page_num, columns):
    gray = pil_image.convert('L')
    w, h = gray.size
    y0, y1 = int(h * 0.08), int(h * 0.92)
    warnings = []
    if columns >= 2:
        # Exclude left binding margin (~10%) and center gutter (~4%).
        c1 = _region_bottom_fill(gray, int(w * 0.11), int(w * 0.48), y0, y1)
        c2 = _region_bottom_fill(gray, int(w * 0.52), int(w * 0.92), y0, y1)
        ratios = [c1, c2]
        if c1 > 0.05 and c2 > 0.15 and (1.0 - c1) >= 0.28:
            warnings.append(
                f'第{page_num}页左栏底部留白约 {int(round((1.0 - c1) * 100))}%，而右栏已有后续内容（疑似连续 keepNext 粘连或提前换栏）'
            )
    else:
        c1 = _region_bottom_fill(gray, int(w * 0.08), int(w * 0.92), y0, y1)
        ratios = [c1]
    return {'column_fill_ratios': ratios, 'warnings': warnings}


def render_docx_pages(docx_bytes, *, pages=None, max_pages=8, width=800, quality=58):
    """Convert .docx -> PDF -> JPEG page images with CJK font support and layout telemetry."""
    from services.draft_first.docx_helpers import pdf_from_docx
    import pypdfium2 as pdfium

    pdf_bytes = pdf_from_docx(docx_bytes)
    cols = _columns_count(docx_bytes)
    doc = pdfium.PdfDocument(BytesIO(pdf_bytes))
    try:
        total = len(doc)
        if pages:
            wanted = [p for p in pages if isinstance(p, int) and 1 <= p <= total][:max_pages]
        else:
            wanted = list(range(1, min(total, max_pages) + 1))
        rendered, all_warnings = [], []
        for pno in wanted:
            page = doc[pno - 1]
            scale = float(width) / max(1.0, float(page.get_width()))
            bitmap = page.render(scale=scale)
            try:
                pil_img = bitmap.to_pil().convert('RGB')
            finally:
                bitmap.close()
                page.close()
            tel = _page_telemetry(pil_img, pno, cols)
            all_warnings.extend(tel['warnings'])
            buf = BytesIO()
            pil_img.save(buf, 'JPEG', quality=quality, optimize=True)
            img_bytes = buf.getvalue()
            rendered.append({
                'page': pno, 'media_type': 'image/jpeg',
                'width': pil_img.width, 'height': pil_img.height,
                'sha256': sha256(img_bytes).hexdigest(),
                'data_base64': base64.b64encode(img_bytes).decode('ascii'),
                'telemetry': tel,
            })
    finally:
        doc.close()
    return {'page_count': total, 'columns': cols, 'pages': rendered, 'warnings': all_warnings}
