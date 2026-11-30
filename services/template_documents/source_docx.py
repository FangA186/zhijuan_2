"""Ordered OOXML paragraphs are authoritative; PDF is only the visual reference."""
from __future__ import annotations

import hashlib
import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image
from pypdf import PdfReader
from .source_coverage import WORD, _paragraph_text
from .source_pdf import ocr_image
from .source_tables import table_cells
from .source_vector import vector_kind, vector_png

DRAWING = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
MC = '{http://schemas.openxmlformats.org/markup-compatibility/2006}'
VML = '{urn:schemas-microsoft-com:vml}'
WORD_DRAWING = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'


def _normal(text):
    return re.sub(r'\s+', '', text)


def _own_images(node, root=True, mode='unknown'):
    if node.tag == MC + 'AlternateContent':
        # Select one supported visual representation, never deduplicate occurrences.
        for branch in node:
            if branch.tag == MC + 'Choice':
                images = _own_images(branch, False, mode)
                if images:
                    return images
        fallback = node.find(MC + 'Fallback')
        return _own_images(fallback, False, mode) if fallback is not None else []
    if not root and node.tag == WORD + 'p':
        return []
    if node.tag == WORD_DRAWING + 'anchor':
        mode = 'floating'
    elif node.tag == WORD_DRAWING + 'inline':
        mode = 'inline'
    reference = node.get(REL + 'embed') if node.tag == DRAWING + 'blip' else None
    if node.tag == VML + 'imagedata':
        reference = node.get(REL + 'id')
        mode = 'legacy_vml'
    found = [(reference, mode)] if reference else []
    return found + sum((_own_images(child, False, mode) for child in node), [])


def _pixels(data):
    with Image.open(io.BytesIO(data)) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError('原件图像尺寸超过安全范围')
        return image.size, hashlib.sha256(image.convert('RGB').tobytes()).hexdigest()


def docx_segments(data, pdf, original, visual, image_segments, assets, template_id, store, prefix, deadline):
    page_texts = [_normal(page.extract_text() or '') for page in PdfReader(io.BytesIO(pdf)).pages]
    by_id = {asset['asset_id']: asset for asset in assets}
    image_locations = {}
    for segment in image_segments:
        if segment['kind'] == 'image' and segment['asset_ref'] in by_id:
            image_locations.setdefault(_pixels(store.read(by_id[segment['asset_ref']]['storage_key'])), segment)
    result, extra, errors = [], [], []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
        cells = table_cells(root, prefix)
        relationships = {}
        if 'word/_rels/document.xml.rels' in archive.namelist():
            for item in ET.fromstring(archive.read('word/_rels/document.xml.rels')):
                if item.get('TargetMode') != 'External':
                    relationships[item.get('Id')] = posixpath.normpath('word/' + item.get('Target', ''))
        for number, paragraph in enumerate(root.iter(WORD + 'p'), 1):
            text = _paragraph_text(paragraph).strip()
            sid = f'{prefix}-xml-p{number}'
            matches = [index + 1 for index, content in enumerate(page_texts)
                       if len(_normal(text)) >= 8 and _normal(text) in content]
            page = matches[0] if len(matches) == 1 else None
            location = {'asset_id': visual['asset_id'] if page else original['asset_id'], 'page': page,
                        'paragraph_id': f'xml-p{number}', 'bbox': None}
            if text:
                result.append({'source_id': sid, **location, 'text': text, 'kind': 'text', 'asset_ref': None,
                               **({'table_cell': cells[id(paragraph)]} if id(paragraph) in cells else {})})
            for index, (reference, anchor_mode) in enumerate(_own_images(paragraph), 1):
                target = relationships.get(reference)
                if not target or not target.startswith('word/media/') or target not in archive.namelist():
                    errors.append({'code': 'DOCX_IMAGE_REFERENCE_MISSING', 'paragraph_id': location['paragraph_id']})
                    continue
                raw = archive.read(target)
                try:
                    converted = vector_png(raw, deadline) if vector_kind(raw) else raw
                    match = image_locations.get(_pixels(converted))
                    if match:
                        image = {**match, 'source_id': f'{sid}-i{index}', 'paragraph_id': location['paragraph_id']}
                    else:
                        with Image.open(io.BytesIO(converted)) as picture:
                            output = io.BytesIO()
                            picture.convert('RGB').save(output, format='PNG')
                        png = output.getvalue()
                        saved = {**store.save(template_id, f'{prefix}-xml-{number}-{index}.png', png),
                                 'role': 'embedded_image'}
                        extra.append(saved)
                        image = {'source_id': f'{sid}-i{index}', **location, 'kind': 'image',
                            'asset_ref': saved['asset_id'], 'text': ocr_image(png, deadline) or
                            '原件内嵌图像；保留图像，不补造内容。'}
                    result.append({**image, 'anchor_mode': anchor_mode,
                        'image_ordinal': index, 'image_relationship_id': reference,
                        'source_image_path': target, 'source_image_sha256': hashlib.sha256(raw).hexdigest(),
                        'source_original_asset_id': original['asset_id'],
                        'source_original_sha256': original.get('sha256')})
                except (OSError, ValueError, RuntimeError, TimeoutError):
                    errors.append({'code': 'DOCX_IMAGE_UNSUPPORTED', 'paragraph_id': location['paragraph_id'],
                                   'message': '原件图像未能安全转写，原始DOCX已保留'})
    return result, extra, errors
