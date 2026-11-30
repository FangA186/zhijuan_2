"""Immutable index of an original Word package for in-place question replacement."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .numbering import read_definitions, paragraph_numbering

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
KINDS = {'p': 'paragraph', 'tbl': 'table'}


def qn(name):
    return '{%s}%s' % (W, name)


def canon(element):
    return sha256(ET.tostring(element, method='c14n')).hexdigest()


def own_text(paragraph):
    """Visible text of the paragraph itself, keeping tabs as column evidence."""
    parts = []
    for node in paragraph.iter():
        if node.tag not in {qn('t'), qn('tab')}:
            continue
        if next(node.iterancestors(qn('p')), None) is not paragraph:
            continue
        parts.append('\t' if node.tag == qn('tab') else (node.text or ''))
    return ''.join(parts)


def _rels(data):
    result = {}
    if not data:
        return result
    for item in ET.fromstring(data):
        kind = item.get('Type', '').rsplit('/', 1)[-1]
        result[item.get('Id')] = {'type': kind, 'target': item.get('Target') or '',
                                 'external': item.get('TargetMode') == 'External'}
    return result


def _package(zip_file, names):
    forbidden = sorted(n for n in names if any(part.lower() in n.lower() for part in
                     ('vbaproject', 'comments', 'customxml', 'footnotes', 'endnotes', 'people')))
    headers = sorted(n for n in names if n.startswith('word/header'))
    footers = sorted(n for n in names if n.startswith('word/footer'))
    return {'parts': sorted(names), 'forbidden_parts': forbidden, 'headers': headers,
            'footers': footers, 'media': sorted(n for n in names if n.startswith('word/media/')),
            'embeddings': sorted(n for n in names if n.startswith('word/embeddings/')),
            'has_numbering': 'word/numbering.xml' in names}


def read_source(source):
    """Validate and index an original package; returns JSON index plus XML nodes."""
    from services.draft_first.template_source_safety import validate_source_package
    validate_source_package(source)
    with ZipFile(BytesIO(source)) as package:
        names = [n for n in package.namelist() if not n.endswith('/')]
        document = ET.fromstring(package.read('word/document.xml'))
        rels = _rels(package.read('word/_rels/document.xml.rels')
                     if 'word/_rels/document.xml.rels' in names else None)
        has_numbering = 'word/numbering.xml' in names
        numbering = read_definitions(package.read('word/numbering.xml')) if has_numbering else {}
        package_info = _package(package, names)
        package_info['sections'] = len(document.findall('.//' + qn('sectPr')))
        package_info['textboxes'] = len(list(document.iter(qn('txbxContent'))))
        package_info['tracked_changes'] = bool(document.xpath(
            '//w:ins | //w:del | //w:moveFrom | //w:moveTo',
            namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}))
        package_info['comments'] = any('comments' in name for name in names)
        footer_parts = {name: sha256(package.read(name)).hexdigest() for name in package_info['footers']}
        header_parts = {name: sha256(package.read(name)).hexdigest() for name in package_info['headers']}
    body = document.find(qn('body'))
    paragraphs = list(body.iter(qn('p')))
    paragraph_ids = {element: 'p%d' % index for index, element in enumerate(paragraphs)}
    markers, counters = {}, {}
    for element in paragraphs:
        markers[paragraph_ids[element]] = paragraph_numbering(element, numbering, counters)
    blocks, section = [], 0
    for index, child in enumerate(body):
        if child.tag == qn('sectPr'):
            continue
        owned = [child] if child.tag == qn('p') else list(child.iter(qn('p')))
        local = child.tag.rsplit('}', 1)[-1]
        block = {'block_id': 'b%d' % index, 'kind': KINDS.get(local, local),
                 'section_index': section,
                 'paragraph_ids': [paragraph_ids[p] for p in owned],
                 'texts': [own_text(p) for p in owned], 'fingerprint': canon(child),
                 'has_section_break': bool(list(child.iter(qn('sectPr'))))}
        if block['paragraph_ids']:
            marker = markers.get(block['paragraph_ids'][0])
            if marker and marker.get('format'):
                block['numbering'] = {k: marker.get(k) for k in ('num_id', 'format', 'number')}
        blocks.append(block)
        if block['has_section_break']:
            section += 1
    for relationship in rels.values():
        relationship.pop('raw', None)
    return {'source_sha256': sha256(source).hexdigest(), 'package': package_info,
            'footer_hashes': footer_parts, 'header_hashes': header_parts,
            'blocks': blocks, 'paragraphs': {key: {'text': own_text(element),
                 'fingerprint': canon(element), 'marker': markers.get(key)}
                 for element, key in paragraph_ids.items()},
            'relationships': rels,
            'elements': {'document': document, 'blocks': {'b%d' % index: child
                         for index, child in enumerate(body) if child.tag != qn('sectPr')},
                         'paragraphs': {key: element for element, key in paragraph_ids.items()}}}


def block_lookup(index):
    return {block['block_id']: block for block in index['blocks']}
