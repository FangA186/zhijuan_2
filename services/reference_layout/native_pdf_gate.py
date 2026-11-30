"""Mechanical PDF hard gates; passing these is not visual/teaching acceptance."""
from collections import Counter
from io import BytesIO
from zipfile import ZipFile

from lxml import etree as ET
from pypdf import PdfReader
import pypdfium2 as pdfium

from .native_model import NS, q


def inspect_pdf(data):
    result = []
    document = pdfium.PdfDocument(data)
    try:
        for page in document:
            width, height = page.get_size()
            text = page.get_textpage()
            bounds, visible = [], 0
            try:
                for index in range(text.count_chars()):
                    value = text.get_text_range(index, 1)
                    if not value.strip():
                        continue
                    visible += 1
                    left, bottom, right, top = text.get_charbox(index)
                    if left < -1 or bottom < -1 or right > width + 1 or top > height + 1:
                        bounds.append(index)
            finally:
                text.close()
            images, outside_images = 0, 0
            for obj in page.get_objects():
                if obj.type != 3:
                    continue
                images += 1
                left, bottom, right, top = obj.get_bounds()
                if left < -1 or bottom < -1 or right > width + 1 or top > height + 1:
                    outside_images += 1
            result.append({'width': width, 'height': height, 'visible_chars': visible,
                'out_of_page_glyphs': len(bounds), 'images': images,
                'out_of_page_images': outside_images})
            page.close()
    finally:
        document.close()
    return result


def validate_native_pdf(docx, pdf, baseline_pdf, *, fidelity_policy=None):
    from .fidelity_policy import page_count_allowed, resolve
    fidelity_policy = resolve(fidelity_policy)
    baseline, actual = inspect_pdf(baseline_pdf), inspect_pdf(pdf)
    errors = []
    if not page_count_allowed(len(baseline), len(actual), fidelity_policy):
        errors.append('NATIVE_PAGE_COUNT_CHANGED')
    for index, page in enumerate(actual):
        if not page['visible_chars'] and not page['images']:
            errors.append('NATIVE_EMPTY_PAGE')
        if page['out_of_page_glyphs']:
            errors.append('NATIVE_GLYPH_OUT_OF_PAGE')
        if page['out_of_page_images']:
            errors.append('NATIVE_IMAGE_OUT_OF_PAGE')
        if baseline and any(abs(page[key] - baseline[min(index, len(baseline)-1)][key]) > 1
                for key in ('width', 'height')):
            errors.append('NATIVE_PAGE_SIZE_CHANGED')
    with ZipFile(BytesIO(docx)) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
    expected_images = len(root.xpath('//a:blip', namespaces=NS))
    if sum(page['images'] for page in actual) < expected_images:
        errors.append('NATIVE_IMAGE_MISSING_IN_PDF')
    if root.xpath('//w:trHeight[@w:hRule="exact"]', namespaces=NS):
        errors.append('NATIVE_EXACT_TABLE_ROW_UNSUPPORTED')
    from .native_textboxes import textbox_mirrors
    mirrors = set(textbox_mirrors(root))
    expected = ''.join(node.text or '' for node in root.xpath('//w:body//w:t', namespaces=NS)
        if not any(parent in mirrors for parent in node.iterancestors()))
    text = ''.join(page.extract_text() or '' for page in PdfReader(BytesIO(pdf)).pages)
    if Counter(''.join(expected.split())) - Counter(''.join(text.split())):
        errors.append('NATIVE_PUBLIC_TEXT_MISSING_IN_PDF')
    return {'status': 'FAIL' if errors else 'PASS', 'errors': sorted(set(errors)), 'fidelity_policy': fidelity_policy,
        'baseline': baseline, 'actual': actual, 'expected_image_occurrences': expected_images,
        'internal_clipping_check': 'REVIEW', 'semantic_review': 'REVIEW'}
