"""Inventory native DOCX layout without rewriting the source package."""
import copy
import hashlib
import json
import posixpath
import re
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .layout_risks import table_height_risks

NS = {
    'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'rel': 'http://schemas.openxmlformats.org/package/2006/relationships',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def shape(element):
    """Namespace-independent property tree; absent means inheritance, not default."""
    if element is None:
        return None
    return {'tag': element.tag.split('}')[-1],
            'attrs': {k.split('}')[-1]: v for k, v in sorted(element.attrib.items())},
            'children': [shape(child) for child in element]}


def properties(node, name):
    return shape(node.find(name, NS))


def inventory(path, body_stop=None):
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
        body = root.find('w:body', NS)
        scoped = ET.Element(body.tag)
        scoped.extend(copy.deepcopy(list(body)[:body_stop]))
        relations = ET.fromstring(archive.read('word/_rels/document.xml.rels'))
        rels = {item.get('Id'): item.get('Target') for item in relations}
        media = {name: sha(archive.read(name)) for name in archive.namelist()
                 if name.startswith('word/media/') and not name.endswith('/')}
        drawings = []
        for item in scoped.findall('.//w:drawing', NS):
            refs = [b.get('{%s}embed' % NS['r']) for b in item.findall('.//a:blip', NS)]
            targets = [rels.get(ref) for ref in refs]
            parts = [posixpath.normpath('word/' + t) if not t.startswith('/') else t[1:]
                     for t in targets if t]
            drawings.append({'extent': [shape(x) for x in item.findall('.//wp:extent', NS)],
                             'transform_extent': [shape(x) for x in item.findall('.//a:ext', NS)],
                             'placement': [shape(x) for x in item if x.tag.endswith(('inline', 'anchor'))],
                             'relationship_ids': refs, 'targets': targets,
                             'media_sha256': [media.get(part) for part in parts],
                             'unresolved_media_targets': [part for part in parts if part not in media]})
        paragraphs = []
        for index, paragraph in enumerate(scoped.findall('.//w:p', NS)):
            text = ''.join(t.text or '' for t in paragraph.findall('.//w:t', NS))
            runs = paragraph.findall('.//w:r', NS)
            paragraphs.append({'index': index, 'text_length': len(text),
                               'text_sha256': sha(text.encode()),
                               'properties': properties(paragraph, 'w:pPr'),
                               'runs': [{'properties': properties(run, 'w:rPr'),
                                         'text_length': len(''.join(t.text or '' for t in run.findall('w:t', NS)))}
                                        for run in runs]})
        tables = []
        for table in scoped.findall('.//w:tbl', NS):
            rows = []
            for row in table.findall('w:tr', NS):
                rows.append({'properties': properties(row, 'w:trPr'),
                             'cells': [properties(cell, 'w:tcPr') for cell in row.findall('w:tc', NS)]})
            tables.append({'properties': properties(table, 'w:tblPr'),
                           'grid': properties(table, 'w:tblGrid'), 'rows': rows})
        texts = ''.join(t.text or '' for t in scoped.findall('.//w:t', NS))
        sections = [shape(item) for item in scoped.findall('.//w:sectPr', NS)]
        packages = archive.namelist()
        revision_tags = ['ins', 'del', 'moveFrom', 'moveTo']
        package_revisions = Counter()
        package_markers = {}
        for name in packages:
            if not name.startswith('word/') or not name.endswith('.xml'):
                continue
            part = ET.fromstring(archive.read(name))
            for tag in revision_tags:
                package_revisions[tag] += len(part.findall('.//w:' + tag, NS))
            content = ''.join(t.text or '' for t in part.findall('.//w:t', NS))
            hits = re.findall('答案解析[：:]?|参考答案[：:]?|正确答案[：:]?', content)
            if hits:
                package_markers[name] = hits
        style_names = [name for name in packages if not name.endswith('/')
                       and (name in ['word/styles.xml', 'word/fontTable.xml', 'word/numbering.xml']
                            or name.startswith('word/theme/'))]
        style_parts = {name: sha(archive.read(name)) for name in style_names}
        semantic_styles = {name: sha(json.dumps(shape(ET.fromstring(archive.read(name))),
                                               ensure_ascii=False, sort_keys=True).encode())
                           for name in style_names}
        fonts = Counter()
        for item in scoped.findall('.//w:rFonts', NS):
            fonts.update(value for key, value in item.attrib.items()
                         if key.split('}')[-1] in ['ascii', 'eastAsia', 'hAnsi', 'cs'])
        sizes = Counter(item.get('{%s}val' % NS['w']) for item in scoped.findall('.//w:sz', NS))
        return {'path': str(path), 'file_sha256': sha(Path(path).read_bytes()),
                'table_fixed_height_risks': [table_height_risks(table, NS) for table in scoped.findall('.//w:tbl', NS)],
                'document_xml_sha256': sha(archive.read('word/document.xml')),
                'body_stop_exclusive': body_stop, 'whole_body_children': len(body),
                'scoped_body_children': len(scoped), 'sections': sections,
                'paragraphs': paragraphs, 'tables': tables, 'drawings': drawings,
                'package_media_sha256': media, 'style_part_sha256': style_parts,
                'style_part_property_sha256': semantic_styles,
                'direct_font_counts': dict(fonts), 'direct_size_halfpoint_counts': dict(sizes),
                'native_ruby_count': len(scoped.findall('.//w:ruby', NS)),
                'revision_counts': {tag: len(scoped.findall('.//w:' + tag, NS))
                                    for tag in revision_tags},
                'whole_package_revision_counts': dict(package_revisions),
                'whole_package_answer_marker_parts': package_markers,
                'comment_parts': [name for name in packages if 'comment' in name.lower()],
                'answer_marker_hits': re.findall('答案解析[：:]?|参考答案[：:]?|正确答案[：:]?', texts),
                'external_relationship_count': sum(r.get('TargetMode') == 'External' for r in relations),
                'property_semantics': 'Direct properties only; absence inherits styles; style package hashes retained.'}
