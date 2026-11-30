"""Prototype vector rasterization with no added VML stroke and exact image crop."""
from io import BytesIO
import time
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from PIL import Image
from pypdf import PdfReader
from services.template_documents.source_vector import vector_kind, _extent, _wrapper
from services.template_documents.source_conversion import docx_to_pdf
from services.template_search.preview import render_pdf_page


W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def exact_vector_png(data, deadline):
    width, height = _extent(data, vector_kind(data))
    raw = _wrapper(data, vector_kind(data), width, height)
    with ZipFile(BytesIO(raw)) as package: entries = {n: package.read(n) for n in package.namelist()}
    root = ET.fromstring(entries['word/document.xml'])
    shape = root.find('.//{urn:schemas-microsoft-com:vml}shape')
    shape.set('stroked', 'f'); shape.set('filled', 'f')
    shape.set('style', f'position:absolute;margin-left:0;margin-top:0;width:{width}pt;height:{height}pt;'
        'mso-position-horizontal-relative:page;mso-position-vertical-relative:page')
    page_size = root.find('.//{%s}pgSz' % W)
    page_size.set('{%s}w' % W, str(round(width * 20)))
    page_size.set('{%s}h' % W, str(round(height * 20)))
    paragraph = root.find('.//{%s}p' % W)
    properties = paragraph.find('{%s}pPr' % W)
    spacing = properties.find('{%s}spacing' % W)
    spacing.set('{%s}line' % W, '1'); spacing.set('{%s}lineRule' % W, 'exact')
    entries['word/document.xml'] = ET.tostring(root)
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as package:
        for name, value in entries.items(): package.writestr(name, value)
    remaining = deadline - time.monotonic()
    if remaining < 1: raise TimeoutError('NORMALIZATION_RASTER_TIMEOUT')
    pdf = docx_to_pdf(output.getvalue(), timeout_seconds=min(20, remaining))
    reader = PdfReader(BytesIO(pdf))
    if len(reader.pages) != 1: raise ValueError('NORMALIZATION_VECTOR_NOT_SINGLE_PAGE')
    page = reader.pages[0]
    if abs(float(page.mediabox.width)-round(width*20)/20) > 0.05 or abs(float(page.mediabox.height)-round(height*20)/20) > 0.05:
        raise ValueError(f'NORMALIZATION_VECTOR_PAGE_FRAME_MISMATCH:{float(page.mediabox.width)},{float(page.mediabox.height)}:{width},{height}')
    raster = Image.open(BytesIO(render_pdf_page(pdf, 1)))
    output = BytesIO(); raster.save(output, 'PNG'); return output.getvalue()
