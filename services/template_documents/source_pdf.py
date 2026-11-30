"""Physical PDF pages/text/images with stable source locations; no question heuristics."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path
import tempfile
import time

from pypdf import PdfReader
from services.template_search.preview import render_pdf_page
from tools.vocab_ocr import run_ocr
from .source_pdf_text import pdf_text_pages


def ocr_image(data: bytes, deadline: float) -> str:
    remaining = deadline - time.monotonic()
    if remaining < 1:
        raise TimeoutError('原件预处理超过时限')
    with tempfile.TemporaryDirectory(prefix='zhijuan-source-ocr-') as name:
        path = Path(name) / 'page.png'
        path.write_bytes(data)
        return run_ocr(str(path), timeout_seconds=min(45, remaining)).strip()


def text_segments(text, asset_id, page, prefix):
    """Group nearby physical lines without inferring section/question boundaries."""
    result, pending = [], []

    def flush():
        if not pending:
            return
        content = '\n'.join(pending)
        paragraph_id = f'{prefix}-p{page}-t{len(result) + 1}'
        result.append({'source_id': paragraph_id, 'asset_id': asset_id, 'page': page,
            'paragraph_id': paragraph_id, 'bbox': None, 'text': content,
            'kind': 'text', 'asset_ref': None})
        pending.clear()

    for line in text.splitlines():
        if not line.strip():
            flush()
        else:
            pending.append(line.strip())
            if len(pending) >= 6 or sum(map(len, pending)) >= 600:
                flush()
    flush()
    return result


def pdf_pages(data, source_ref, template_id, store, *, deadline, prefix, text_from_docx=False):
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 100:
        raise ValueError('PDF加密或页数不在1至100页范围内')
    pages, segments, assets, errors = [], [], [], []
    ordered = None if text_from_docx else pdf_text_pages(data, len(reader.pages))
    image_cache = {}
    for index, page in enumerate(reader.pages, 1):
        if time.monotonic() >= deadline:
            raise TimeoutError('原件预处理超过时限，未继续截断解析')
        width, height = float(page.mediabox.width), float(page.mediabox.height)
        preview = render_pdf_page(data, index, timeout_seconds=min(15, deadline - time.monotonic()))
        preview_ref = {**store.save(template_id, f'{prefix}-page-{index}.png', preview),
                       'role': 'page_preview'}
        assets.append(preview_ref)
        placements = []

        def on_operator(operator, arguments, matrix, _text_matrix):
            if operator == b'Do':
                placements.append((str(arguments[0]), list(matrix)))

        physical_text = page.extract_text(visitor_operand_before=on_operator) or ''
        text = ordered[index - 1] if ordered is not None else physical_text
        scanned = not text_from_docx and len(text.strip()) < 12
        # PDFs can mix a scanned original with editable replacement text.
        # Any readable text does not prove that the rest of the page was read.
        # Visible glyphs may be outlines/Form XObjects, not discoverable images.
        # Verify every native PDF page visually, even when some text is readable.
        mixed = not text_from_docx and not scanned
        visual_text = ocr_image(preview, deadline) if scanned or mixed else ''
        if scanned:
            text = visual_text
        if (scanned or mixed) and not visual_text:
            errors.append({'code': 'PAGE_TEXT_UNREADABLE', 'page': index,
                           'message': '图像或混合页面没有完整OCR文字，不能宣称完整识别'})
        current = text_segments(text, source_ref['asset_id'], index, prefix)
        if mixed:
            # Keep native precision and independent whole-page OCR evidence.
            # They describe the same physical page, not two sets of questions.
            current += text_segments(visual_text, source_ref['asset_id'], index, prefix + '-visual')
        for number, (name, matrix) in enumerate(placements, 1):
            if scanned:
                continue  # Whole scanned page is already retained as the source preview.
            try:
                embedded = page.images[name]
            except (KeyError, IndexError):
                continue  # Form XObjects are traversed by the PDF text extractor.
            output = io.BytesIO()
            embedded.image.convert('RGBA').save(output, format='PNG')
            raw = output.getvalue()
            digest = hashlib.sha256(raw).hexdigest()
            if digest not in image_cache:
                ref = {**store.save(template_id, f'{prefix}-image-{len(image_cache) + 1}.png', raw),
                       'role': 'embedded_image'}
                image_cache[digest] = (ref, ocr_image(raw, deadline) if min(embedded.image.size) > 12 else '')
                assets.append(ref)
            ref, image_text = image_cache[digest]
            a, b, c, d, x, y = map(float, matrix)
            bbox = [x / width, 1 - (y + d) / height, a / width, d / height]
            if b or c or min(bbox) < 0 or bbox[0] + bbox[2] > 1.01 or bbox[1] + bbox[3] > 1.01:
                bbox = None
            sid = f'{prefix}-p{index}-i{number}'
            current.append({'source_id': sid, 'asset_id': source_ref['asset_id'], 'page': index,
                'paragraph_id': sid, 'bbox': bbox, 'kind': 'image', 'asset_ref': ref['asset_id'],
                'text': image_text or '原件内嵌图像；文字未转写，保留图像原件，不补造描述。'})
        segments.extend(current)
        pages.append({'asset_id': source_ref['asset_id'], 'page': index,
            'preview_asset_id': preview_ref['asset_id'], 'width': width, 'height': height,
            'source_ids': [item['source_id'] for item in current], 'ocr_used': scanned or mixed, 'mixed_page_ocr': mixed})
    return pages, segments, assets, errors
