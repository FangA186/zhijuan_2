"""Read only proven numeric footer geometry and finite public logical page labels."""
import copy
import re
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from pypdf import PdfReader
from .native_model import NS as BASE_NS, q
NS = {**BASE_NS, "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
      "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"}
from .native_package import resolve

PAGE = re.compile(r'第\s*(\d{1,3})\s*页\s*共\s*(\d{1,3})\s*页')
ALLOWED_PROPERTIES = {'pStyle', 'widowControl', 'tabs', 'snapToGrid', 'spacing', 'ind', 'jc'}


def safe_properties(node):
    result = ET.Element(q('pPr'))
    if node is not None:
        for child in node:
            if ET.QName(child).localname not in ALLOWED_PROPERTIES:
                raise ValueError('NATIVE_FOOTER_PARAGRAPH_PROPERTY_UNSUPPORTED')
            if any(key.startswith('{' + NS['r'] + '}') for item in child.iter() for key in item.attrib):
                raise ValueError('NATIVE_FOOTER_RELATION_UNSUPPORTED')
            result.append(copy.deepcopy(child))
    return result


def _geometry(anchor):
    h, v, extent = (anchor.find(key, NS) for key in ('wp:positionH', 'wp:positionV', 'wp:extent'))
    if (h is None or v is None or extent is None or h.get('relativeFrom') != 'margin'
            or v.get('relativeFrom') != 'paragraph'):
        raise ValueError('NATIVE_FOOTER_ANCHOR_UNSUPPORTED')
    try:
        values = [int(h.find('wp:posOffset', NS).text), int(v.find('wp:posOffset', NS).text),
                  int(extent.get('cx')), int(extent.get('cy'))]
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError('NATIVE_FOOTER_GEOMETRY_INVALID') from exc
    if any(abs(value) > 25_400_000 for value in values) or min(values[2:]) <= 0:
        raise ValueError('NATIVE_FOOTER_GEOMETRY_INVALID')
    return [value / 12700 for value in values]


def _signature(node):
    return (node.tag, tuple(sorted(node.attrib.items())), node.text, tuple(_signature(c) for c in node))


def _source_footer(data):
    root = ET.fromstring(data, ET.XMLParser(resolve_entities=False, no_network=True))
    if root.xpath('.//w:instrText|.//w:fldSimple|.//w:fldChar|.//w:object|.//w:altChunk', namespaces=NS):
        raise ValueError('NATIVE_FOOTER_FIELD_UNSUPPORTED')
    if any(key.startswith('{' + NS['r'] + '}') for node in root.iter() for key in node.attrib):
        raise ValueError('NATIVE_FOOTER_RELATION_UNSUPPORTED')
    paragraphs = root.findall('w:p', NS)
    if len(paragraphs) != 1: raise ValueError('NATIVE_FOOTER_PARAGRAPH_UNSUPPORTED')
    paragraph, frames, titles, current = paragraphs[0], [], [], ''
    for run in paragraph.findall('w:r', NS):
        alternate = run.find('mc:AlternateContent', NS)
        if alternate is not None:
            boxes = alternate.findall('.//w:txbxContent', NS)
            if len(boxes) != 2 or _signature(boxes[0]) != _signature(boxes[1]):
                raise ValueError('NATIVE_FOOTER_MIRROR_MISMATCH')
            text = ''.join(boxes[0].xpath('.//w:t/text()', namespaces=NS))
            match = PAGE.fullmatch(text.strip()) if text.strip() else None
            if text.strip() and not match: raise ValueError('NATIVE_FOOTER_NONPUBLIC_TEXTBOX')
            anchor = alternate.find('.//wp:anchor', NS)
            if anchor is None: raise ValueError('NATIVE_FOOTER_ANCHOR_UNSUPPORTED')
            frames.append({'geometry': _geometry(anchor), 'text': text,
                'page': int(match[1]) if match else None, 'total': int(match[2]) if match else None,
                'properties': safe_properties(boxes[0].find('w:p/w:pPr', NS))})
        own = ''.join(run.xpath('./w:t/text()', namespaces=NS))
        if own and not own.strip():
            if current: titles.append(current); current = ''
        else: current += own
    if current: titles.append(current)
    if len(frames) != 3 or len([f for f in frames if f['page']]) != 2 or len(titles) != 2:
        raise ValueError('NATIVE_FOOTER_DUAL_LAYOUT_UNSUPPORTED')
    return {'properties': safe_properties(paragraph.find('w:pPr', NS)), 'frames': frames, 'source_titles': titles}


def _title_origins(pdf, footer):
    found = []
    labels = [re.sub(r'\s+', '', f['text']) for f in footer['frames'] if f['page']]
    targets = [re.sub(r'\s+', '', text) for text in footer['source_titles']]
    for page in PdfReader(BytesIO(pdf), strict=True).pages:
        chunks = []
        def visit(text, cm, tm, font, size):
            if 0 < tm[5] < 85 and text.strip(): chunks.append((re.sub(r'\s+', '', text), tm[4], tm[5]))
        page.extract_text(visitor_text=visit)
        text = ''.join(c[0] for c in chunks)
        if not all(label in text for label in labels): continue
        offsets, cursor = {}, 0
        for chunk, x, y in chunks:
            offsets[cursor] = (x, y); cursor += len(chunk)
        points, start = [], 0
        for target in targets:
            offset = text.find(target, start)
            if offset not in offsets: raise ValueError('NATIVE_FOOTER_TITLE_MEASUREMENT_UNPROVEN')
            points.append(offsets[offset]); start = offset + len(target)
        found.append(points)
    if not found or any(any(abs(a-b) > .1 for pa,pb in zip(found[0],row) for a,b in zip(pa,pb)) for row in found):
        raise ValueError('NATIVE_FOOTER_TITLE_MEASUREMENT_UNPROVEN')
    return found[0]


def footer_geometry(source, converter):
    with ZipFile(BytesIO(source)) as archive:
        document = ET.fromstring(archive.read('word/document.xml'))
        rels = ET.fromstring(archive.read('word/_rels/document.xml.rels'))
        targets = {r.get('Id'): resolve('word/document.xml', r.get('Target')) for r in rels
                   if r.get('Type', '').endswith('/footer') and r.get('TargetMode') != 'External'}
        ids = list(dict.fromkeys(document.xpath('.//w:footerReference/@r:id', namespaces=NS)))
        if not ids: return {}
        if any(identifier not in targets for identifier in ids): raise ValueError('NATIVE_FOOTER_RELATION_UNSUPPORTED')
        parts = {targets[identifier]: archive.read(targets[identifier]) for identifier in ids}
        supported = [b'AlternateContent' in data for data in parts.values()]
        if not any(supported): return {}
        if not all(supported): raise ValueError('NATIVE_FOOTER_DUAL_LAYOUT_UNSUPPORTED')
        for part in parts:
            relation_part = part.rsplit('/',1)[0] + '/_rels/' + part.rsplit('/',1)[1] + '.rels'
            if relation_part in archive.namelist():
                relations = ET.fromstring(archive.read(relation_part))
                if any(r.get('TargetMode') == 'External' for r in relations):
                    raise ValueError('NATIVE_FOOTER_RELATION_UNSUPPORTED')
        result = {part: _source_footer(data) for part,data in parts.items()}
        pages = sorted(f['page'] for value in result.values() for f in value['frames'] if f['page'])
        if pages != list(range(1, len(pages)+1)) or any(f['total'] != len(pages)
                for value in result.values() for f in value['frames'] if f['page']):
            raise ValueError('NATIVE_FOOTER_PAGE_SEQUENCE_INVALID')
        pdf = converter(source)
        for value in result.values():
            value['title_origins'] = _title_origins(pdf, value)
            del value['source_titles']
        return result
