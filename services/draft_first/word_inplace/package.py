"""Rebuild a safe student package that keeps preserved frame parts byte-identical."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
from hashlib import sha256
from lxml import etree as ET
from services.reference_layout.native_package import (xml_bytes, rels_name, resolve,
                                                      referenced_ids, STATIC, FORBIDDEN)
from services.reference_layout.native_text import clean_revision_markup, reject_unsafe_fields
from services.reference_layout.native_model import NS

W = NS['w']
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
CORE = ('http://schemas.openxmlformats.org/package/2006/metadata/core-properties',
        'http://purl.org/dc/elements/1.1/')


def _core(title):
    root = ET.Element('{%s}coreProperties' % CORE[0],
                      nsmap={'cp': CORE[0], 'dc': CORE[1]})
    ET.SubElement(root, '{%s}title' % CORE[1]).text = title
    ET.SubElement(root, '{%s}creator' % CORE[1]).text = '知卷'
    return xml_bytes(root)


def _assert_preserved_frame(source, data, plan):
    for part, expected in plan['preserve']['footer_hashes'].items():
        if sha256(data[part]).hexdigest() != expected:
            raise ValueError('页脚未按计划保留：' + part)
    for part, expected in plan['preserve']['header_hashes'].items():
        if sha256(data[part]).hexdigest() != expected:
            raise ValueError('页眉未按计划保留：' + part)


def _needs_clean(root):
    local = {ET.QName(node).localname for node in root.iter()}
    return bool(local & {'ins', 'del', 'delText', 'moveFrom', 'moveTo', 'commentReference',
                         'vanish', 'webHidden', 'docVars', 'mailMerge'})


def _clean_public(root):
    clean_revision_markup(root)
    for node in root.xpath('//w:docVars|//w:mailMerge', namespaces=NS):
        node.getparent().remove(node)


def word_inplace_package(source, document_root, content, plan, part_overrides=None):
    """Keep reachable frame parts, drop unused old-question media and metadata."""
    with ZipFile(BytesIO(source)) as archive:
        data = {name: archive.read(name) for name in archive.namelist() if not name.endswith('/')}
    data['word/document.xml'] = xml_bytes(document_root)
    data['docProps/core.xml'] = _core(content['title'])
    data.update(part_overrides or {})
    _assert_preserved_frame(source, data, plan)
    reachable, pending, replaced = set(), ['word/document.xml', 'docProps/core.xml'], {}
    while pending:
        part = pending.pop()
        if part in reachable:
            continue
        if part not in data:
            raise ValueError('引用部件缺失：' + part)
        reachable.add(part)
        root = None
        if part.endswith('.xml'):
            root = ET.fromstring(data[part])
            if ET.QName(root).namespace == W:
                if part == 'word/document.xml':
                    _clean_public(root)
                    reject_unsafe_fields(root)
                    data[part] = xml_bytes(root)
                elif _needs_clean(root):
                    _clean_public(root)
                    data[part] = xml_bytes(root)
        relationship_part = rels_name(part)
        if relationship_part not in data:
            continue
        relationships = ET.fromstring(data[relationship_part])
        used = referenced_ids(root) if root is not None else set()
        if used - {relation.get('Id') for relation in relationships}:
            raise ValueError('文档引用关系缺失：' + part)
        for relation in list(relationships):
            kind = relation.get('Type', '').rsplit('/', 1)[-1]
            keep = (kind in STATIC or relation.get('Id') in used) and kind not in FORBIDDEN
            if relation.get('TargetMode') == 'External':
                raise ValueError('学生文件不能保留外部关系')
            if not keep:
                relationships.remove(relation)
                continue
            target = resolve(part, relation.get('Target'))
            pending.append(target)
            if kind in {'image', 'oleObject', 'package'} and part == 'word/document.xml':
                replaced[relation.get('Id')] = target
        data[relationship_part] = xml_bytes(relationships)
        reachable.add(relationship_part)
    root_rels = ET.fromstring(data['_rels/.rels'])
    for relation in list(root_rels):
        if relation.get('Target').lstrip('/') not in reachable:
            root_rels.remove(relation)
    data['_rels/.rels'] = xml_bytes(root_rels)
    reachable.add('_rels/.rels')
    data['[Content_Types].xml'] = _content_types(data['[Content_Types].xml'], reachable)
    reachable.add('[Content_Types].xml')
    package = {name: data[name] for name in reachable}
    from services.draft_first.template_bookmarks import restore_public_bookmarks
    return restore_public_bookmarks(package, content)


def _content_types(raw, reachable):
    types = ET.fromstring(raw)
    for element in list(types):
        if element.tag.endswith('Override') and element.get('PartName', '').lstrip('/') not in reachable:
            types.remove(element)
    return xml_bytes(types)


def write_package(parts, target):
    """Deterministic ZIP (fixed member timestamps) so equal inputs give equal artifacts."""
    with ZipFile(target, 'w', compression=ZIP_DEFLATED) as archive:
        for name in sorted(parts):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, parts[name])
