"""Content safety stays strict even when presentation tolerances are relaxed."""
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from services.reference_layout.native_pdf_gate import inspect_pdf


def image_and_page_errors(docx, pdf):
    pages = inspect_pdf(pdf)
    errors = []
    for index, page in enumerate(pages, 1):
        if page['out_of_page_glyphs'] or page['out_of_page_images']:
            errors.append({'page':index, 'reason':'PDF文字或图片超出纸张，不能以近似版式放行'})
        if not page['visible_chars'] and not page['images']:
            errors.append({'page':index, 'reason':'生成了空白页'})
    with ZipFile(BytesIO(docx)) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
    expected = len(root.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}blip'))
    if sum(p['images'] for p in pages) < expected:
        errors.append({'page':None, 'reason':'PDF缺少Word中的图片，不能以近似版式放行'})
    return errors
