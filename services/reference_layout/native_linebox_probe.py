"""Private zero-character paragraph links; probes are never returned as artifacts."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from .native_model import NS, q

PREFIX = 'urn:zhijuan-linebox:'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'


def package(data):
    with ZipFile(BytesIO(data)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    return files, ET.fromstring(files['word/document.xml'])


def write_package(files, root):
    output = BytesIO()
    files = dict(files)
    files['word/document.xml'] = ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for name, data in files.items(): archive.writestr(name, data)
    return output.getvalue()


def simple_body_paragraph(node):
    if node.getparent().tag != q('body'): return False
    if any(child.tag not in {q('pPr'), q('r')} for child in node): return False
    runs = node.findall('w:r', NS)
    return bool(runs) and all(all(child.tag in {q('rPr'), q('t')} for child in run) for run in runs)


def make_probe(data, ids):
    if len(ids) != len(set(ids)): raise ValueError('NATIVE_LINEBOX_DUPLICATE_SOURCE_ID')
    files, root = package(data)
    paragraphs = root.findall('.//w:p', NS)
    if len(paragraphs) != len(ids): raise ValueError('NATIVE_LINEBOX_PARAGRAPH_COUNT_CHANGED')
    rels = ET.fromstring(files['word/_rels/document.xml.rels'])
    existing = {item.get('Id') for item in rels}
    eligible = []
    for index, (pid, node) in enumerate(zip(ids, paragraphs, strict=True)):
        if not simple_body_paragraph(node): continue
        rid = f'nativeLinebox{index}'
        if rid in existing: raise ValueError('NATIVE_LINEBOX_RELATION_COLLISION')
        ET.SubElement(rels, '{' + REL + '}Relationship', Id=rid,
            Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',
            Target=PREFIX + pid, TargetMode='External')
        for run in list(node.findall('w:r', NS)):
            position = node.index(run)
            node.remove(run)
            link = ET.Element(q('hyperlink'), {'{' + NS['r'] + '}id': rid})
            link.append(run); node.insert(position, link)
        eligible.append(pid)
    files['word/_rels/document.xml.rels'] = ET.tostring(rels, encoding='UTF-8', xml_declaration=True, standalone=True)
    return write_package(files, root), set(eligible)
