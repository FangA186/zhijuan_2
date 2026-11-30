"""Rasterize inert WMF/EMF previews through the existing isolated DOCX renderer."""
import io
import math
import struct
import time
import zipfile

from PIL import Image
from pypdf import PdfReader
from .source_conversion import docx_to_pdf
from services.template_search.preview import render_pdf_page

MAX_VECTOR_BYTES = 4 * 1024 * 1024


def vector_kind(data):
    if data[:4] == b'\xd7\xcd\xc6\x9a':
        return 'wmf'
    if len(data) >= 44 and data[:4] == b'\x01\x00\x00\x00' and data[40:44] == b' EMF':
        return 'emf'
    return None


def _extent(data, kind):
    if not 22 <= len(data) <= MAX_VECTOR_BYTES:
        raise ValueError('矢量预览大小不合法')
    if kind == 'wmf':
        if len(data) < 40:
            raise ValueError('WMF预览头不完整')
        left, top, right, bottom, units = struct.unpack_from('<hhhhH', data, 6)
        if not units:
            raise ValueError('WMF预览单位无效')
        width, height = (right-left)*72/units, (bottom-top)*72/units
    elif kind == 'emf':
        if len(data) < 88 or struct.unpack_from('<I', data, 48)[0] != len(data):
            raise ValueError('EMF预览头不完整')
        left, top, right, bottom = struct.unpack_from('<iiii', data, 24)
        width, height = (right-left)*72/2540, (bottom-top)*72/2540
    else:
        raise ValueError('不支持的矢量预览格式')
    if not all(math.isfinite(value) and 0 < value <= 1440 for value in (width, height)):
        raise ValueError('矢量预览尺寸超出安全范围')
    return max(width, 1), max(height, 1)


def _wrapper(data, kind, width, height):
    # Only one media blob is copied; no OLE, fields, external relationships or source text.
    document = f'''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:v="urn:schemas-microsoft-com:vml"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>
 <w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr><w:r><w:pict>
 <v:shape style="width:{width}pt;height:{height}pt"><v:imagedata r:id="preview"/></v:shape>
 </w:pict></w:r></w:p><w:sectPr>
 <w:pgSz w:w="{int(width*20)+40}" w:h="{int(height*20)+80}"/>
 <w:pgMar w:top="0" w:right="0" w:bottom="0" w:left="0" w:header="0" w:footer="0"/>
 </w:sectPr></w:body></w:document>'''
    relationships = 'http://schemas.openxmlformats.org/package/2006/relationships'
    content = io.BytesIO()
    with zipfile.ZipFile(content, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Default Extension="{kind}" ContentType="image/x-{kind}"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>')
        archive.writestr('_rels/.rels', f'<Relationships xmlns="{relationships}">'
            '<Relationship Id="document" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        archive.writestr('word/document.xml', document)
        archive.writestr('word/_rels/document.xml.rels', f'<Relationships xmlns="{relationships}">'
            '<Relationship Id="preview" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            f'relationships/image" Target="media/preview.{kind}"/></Relationships>')
        archive.writestr(f'word/media/preview.{kind}', data)
    return content.getvalue()


def vector_png(data, deadline):
    kind = vector_kind(data)
    width, height = _extent(data, kind)
    remaining = deadline - time.monotonic()
    if remaining < 1:
        raise TimeoutError('矢量预览转换已超时')
    pdf = docx_to_pdf(_wrapper(data, kind, width, height), timeout_seconds=min(20, remaining))
    if len(PdfReader(io.BytesIO(pdf)).pages) != 1:
        raise ValueError('矢量预览未生成单页结果')
    remaining = deadline - time.monotonic()
    if remaining < 1:
        raise TimeoutError('矢量预览转换已超时')
    png = render_pdf_page(pdf, 1, timeout_seconds=min(15, remaining))
    if len(png) > 12 * 1024 * 1024:
        raise ValueError('矢量预览输出过大')
    with Image.open(io.BytesIO(png)) as image:
        if image.format != 'PNG' or image.width * image.height > 40_000_000:
            raise ValueError('矢量预览像素超限')
        image.load()
    return png
