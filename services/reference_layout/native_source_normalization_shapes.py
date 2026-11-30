"""Narrow legacy equation-preview replacement, preserving surrounding Word runs."""
from copy import deepcopy
from io import BytesIO
import hashlib
import re

from docx import Document
from docx.shared import Emu
from lxml import etree as ET

from .native_model import NS, q

V = 'urn:schemas-microsoft-com:vml'
O = 'urn:schemas-microsoft-com:office:office'
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'


def equation_preview(node, *, drawing_id):
    ns = {**NS, 'v': V, 'o': O}
    if node.tag != q('object'): raise ValueError('NORMALIZATION_OBJECT_TYPE_UNSUPPORTED')
    shapes, objects = node.findall('{%s}shape' % V), node.findall('{%s}OLEObject' % O)
    allowed = {'{%s}shape' % V, '{%s}shapetype' % V, '{%s}OLEObject' % O}
    if len(shapes) != 1 or len(objects) != 1 or any(child.tag not in allowed for child in node):
        raise ValueError('NORMALIZATION_OBJECT_CONTENT_UNSUPPORTED')
    shape, ole = shapes[0], objects[0]
    if (ole.get('Type') != 'Embed' or ole.get('ProgID') != 'Equation.DSMT4'
            or ole.get('DrawAspect') != 'Content' or ole.get('ShapeID') != shape.get('id')):
        raise ValueError('NORMALIZATION_OLE_PREVIEW_UNTRUSTED')
    children = list(shape)
    if len(children) != 1 or children[0].tag != '{%s}imagedata' % V:
        raise ValueError('NORMALIZATION_EQUATION_PREVIEW_REQUIRED')
    image = children[0]
    rid, ole_rid = image.get('{%s}id' % NS['r']), ole.get('{%s}id' % NS['r'])
    style = shape.get('style', '')
    match = re.fullmatch(r'width:([0-9.]+)pt;height:([0-9.]+)pt', style)
    if not rid or not ole_rid or not match: raise ValueError('NORMALIZATION_GEOMETRY_UNSUPPORTED')
    extents = [round(float(value) * 12700) for value in match.groups()]
    if any(value <= 0 or value > 18_288_000 for value in extents):
        raise ValueError('NORMALIZATION_GEOMETRY_UNSUPPORTED')
    return rid, ole_rid, extents


def image_drawing(data, rid, extent, drawing_id):
    document = Document(); run = document.add_paragraph().add_run()
    run.add_picture(BytesIO(data), width=Emu(extent[0]), height=Emu(extent[1]))
    drawing = ET.fromstring(ET.tostring(run._r.find(q('drawing'))))
    for inline in drawing.iter('{%s}inline' % WP):
        for side in ('distT', 'distB', 'distL', 'distR'): inline.set(side, '0')
    for blip in drawing.xpath('.//a:blip', namespaces=NS): blip.set('{%s}embed' % NS['r'], rid)
    for item in drawing.iter('{%s}docPr' % WP):
        item.set('id', str(drawing_id)); item.set('name', f'Normalized equation preview {drawing_id}')
    return drawing


def preserved_textboxes(root, *, strip_editing_cache=False):
    result = []
    paragraph_ids={node:f'xml-p{index}' for index,node in enumerate(root.iter(q('p')),1)}
    for index, node in enumerate(root.iter(q('pict')), 1):
        shapes = node.findall('{%s}shape' % V)
        if len(shapes) != 1: raise ValueError('NORMALIZATION_PICT_UNSUPPORTED')
        shape = shapes[0]
        allowed_attributes={'id','type','style','fillcolor','stroked','strokeweight','{%s}spid'%O,'{%s}gfxdata'%O}
        if set(shape.attrib)-allowed_attributes:raise ValueError('NORMALIZATION_TEXTBOX_ATTRIBUTE_UNSUPPORTED')
        cache=shape.get('{%s}gfxdata'%O)
        if strip_editing_cache and cache is not None:del shape.attrib['{%s}gfxdata'%O]
        boxes = shape.findall('{%s}textbox' % V)
        if len(boxes) != 1 or shape.xpath('.//v:imagedata|.//o:OLEObject', namespaces={'v': V, 'o': O}):
            raise ValueError('NORMALIZATION_PICT_UNSUPPORTED')
        content = boxes[0].find(q('txbxContent'))
        allowed = {q(name) for name in ('txbxContent', 'p', 'pPr', 'r', 'rPr', 't', 'rFonts',
            'sz', 'szCs', 'b', 'bCs', 'jc', 'lang', 'spacing', 'color', 'i', 'iCs')}
        if content is None or any(item.tag not in allowed for item in content.iter()):
            raise ValueError('NORMALIZATION_TEXTBOX_CONTENT_UNSUPPORTED')
        owner=next(node.iterancestors(q('p')),None)
        if owner not in paragraph_ids:raise ValueError('NORMALIZATION_TEXTBOX_ANCHOR_MISSING')
        result.append({'textbox_index': index, 'paragraph_id':paragraph_ids[owner],
            'content_paragraph_ids':[paragraph_ids[p] for p in content.iter(q('p'))], 'paragraph_count': len(list(content.iter(q('p')))),
            'disposition': 'PRESERVED_VISUAL_XML_EDITING_CACHE_REMOVED' if cache is not None and strip_editing_cache else 'PRESERVED_ORIGINAL_XML',
            'removed_editing_cache_sha256':hashlib.sha256(cache.encode()).hexdigest() if cache is not None and strip_editing_cache else None,
            'native_admission': 'REVIEW'})
    return result
