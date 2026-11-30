"""Bounded scanned-PDF text candidates in the PDF's physical coordinate frame.

OCR remains private, unreviewed source evidence. It never locks layout or supplies
student content; rotated/cropped pages require an explicit geometry path.
"""
import math
import time
import io
import shutil
import subprocess
import tempfile
from pathlib import Path
from pypdf import PdfReader
from .question_labels import label_candidate


def rows_to_elements(rows, page_number, width, height):
    elements, parent = [], None
    for index, row in enumerate(rows, 1):
        box = row.get('bbox')
        confidence = row.get('confidence')
        if (not isinstance(box, list) or len(box) != 4
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)
                or type(confidence) not in (int, float) or not 0 <= confidence <= 1
                or not isinstance(row.get('text'), str) or not row['text'].strip()):
            raise ValueError('PDF_OCR_INVALID_ROW')
        x, bottom, w, h = box
        if min(x, bottom) < 0 or min(w, h) <= 0 or x+w > 1.000001 or bottom+h > 1.000001:
            raise ValueError('PDF_OCR_OUTSIDE_PAGE')
        label = label_candidate(row['text'], parent)
        parent = label['next_parent']
        source_id = f'pdf-{page_number}-ocr-{index}'
        elements.append({'id': source_id, 'source_id': source_id, 'source_ids': [source_id],
            'page': page_number, 'type': 'text', 'role': 'unknown', 'text': row['text'],
            'bbox': {'x': x*width, 'y': (1-bottom-h)*height, 'width': w*width, 'height': h*height},
            'confidence': float(confidence), 'handwriting_status': 'unknown',
            'number_label_candidate': label['printed_label'],
            'parent_label_candidate': label['parent_label'],
            'question_ref': f"pdf:p{page_number}:{label['question_ref']}:occ:{index}" if label['question_ref'] else None,
            'fixed_text': None, 'style': {}, 'editable': False, 'source_method': 'local_pdf_ocr'})
    return elements


def render_page(data, number, timeout):
    # 与 pdf_bbox 的 pdftotext 同一解析约定：显式路径优先，PATH 兜底。
    import os
    binary = os.getenv('ZHIJUAN_PDFTOPPM_PATH') or shutil.which('pdftoppm')
    if not binary:
        raise RuntimeError('PDF_OCR_RENDERER_UNAVAILABLE')
    with tempfile.TemporaryDirectory(prefix='zhijuan-scan-ocr-') as folder:
        source, target = Path(folder)/'source.pdf', Path(folder)/'page'
        source.write_bytes(data)
        subprocess.run([binary, '-f', str(number), '-l', str(number), '-singlefile',
            '-r', '144', '-png', str(source), str(target)], check=True,
            capture_output=True, timeout=timeout)
        return target.with_suffix('.png').read_bytes()


def add_scanned_pdf_candidates(data, pages, *, timeout=120, recognize=None, render=render_page):
    if recognize is None:
        from .image_vision import _run
        recognize = lambda png, remaining: _run(png, remaining, single_orientation=True)
    deadline, issues = time.monotonic()+timeout, []
    document = PdfReader(io.BytesIO(data))
    for index, target in enumerate(pages):
        if target.get('elements'):
            continue
        page = document.pages[index]
        if int(page.get('/Rotate', 0)) % 360 or page.cropbox != page.mediabox:
            issues.append({'code': 'PDF_OCR_GEOMETRY_UNSUPPORTED', 'detail': f'第{index+1}页裁切或旋转需独立几何核对。'})
            continue
        try:
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise TimeoutError('PDF_OCR_DEADLINE')
            png = render(data, index+1, remaining)
            remaining = deadline-time.monotonic()
            if remaining <= 0: raise TimeoutError('PDF_OCR_DEADLINE')
            result = recognize(png, remaining)
            orientations = result.get('orientations') or []
            if len(orientations) != 1 or orientations[0].get('rotation') != 0:
                raise ValueError('PDF_OCR_ORIENTATION_UNVERIFIED')
            elements = rows_to_elements(orientations[0]['text'], index+1, float(page.mediabox.width), float(page.mediabox.height))
            target['elements'] = elements
            target['ocr_review_required'] = True
            issues.append({'code': 'PDF_OCR_REVIEW_REQUIRED', 'detail': f'第{index+1}页已提取{len(elements)}个OCR候选，尚未确认文字、手写状态或题区绑定。'})
        except (ValueError, RuntimeError, TimeoutError, KeyError, TypeError, OSError, subprocess.SubprocessError):
            issues.append({'code': 'PDF_OCR_UNAVAILABLE', 'detail': f'第{index+1}页OCR失败或不支持；未将空结果当作通过。'})
    return issues
