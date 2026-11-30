"""Build a minimal reachable student package without original answer or history parts."""
import posixpath
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as ET

from .native_model import NS, R
from .native_text import clean_revision_markup, footer_fields, reject_unsafe_fields

REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
STATIC = {'styles', 'settings', 'numbering', 'theme', 'fontTable', 'webSettings'}
FORBIDDEN = {'comments', 'commentsExtended', 'commentsIds', 'people', 'customXml',
             'attachedTemplate', 'thumbnail', 'extended-properties', 'custom-properties'}


def xml_bytes(root):
    return ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)


def referenced_ids(root):
    return {value for element in root.iter() for key,value in element.attrib.items()
            if key.startswith('{' + R + '}')}


def rels_name(part):
    directory, name = posixpath.split(part)
    return posixpath.join(directory, '_rels', name + '.rels')


def resolve(part, target):
    value = posixpath.normpath(posixpath.join(posixpath.dirname(part), target))
    if value.startswith('../') or value.startswith('/'):
        raise ValueError('Relationship escaped the document package')
    return value


def sanitized(source, document, replacement_images, *, expected_image_count=6, title='新编语文测试卷', creator='知卷本地版式验证', relationship_clones=None, header_builder=None, center_footer=False):
    with ZipFile(source) as archive:
        data = {name: archive.read(name) for name in archive.namelist() if not name.endswith('/')}
    data['word/document.xml'] = xml_bytes(document)
    rels = ET.fromstring(data['word/_rels/document.xml.rels'])
    if relationship_clones is not None:
        from .native_relationship_clones import clone_image_relationships
        if not set(relationship_clones) <= set(replacement_images):
            raise ValueError('NATIVE_IMAGE_CLONE_WITHOUT_REPLACEMENT')
        clone_image_relationships(rels, relationship_clones, data)
    images, replaced_ids = {}, set()
    for relation in rels:
        if relation.get('Id') in replacement_images:
            raw = replacement_images[relation.get('Id')]
            if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
                raise ValueError('Native replacements require PNG bytes')
            import hashlib
            name = hashlib.sha256(raw).hexdigest() + '.png'
            target = 'word/media/' + name
            relation.set('Target', 'media/' + name)
            images[target] = raw
            replaced_ids.add(relation.get('Id'))
    if len(replaced_ids) != expected_image_count or replaced_ids != set(replacement_images):
        raise ValueError('Every retained student figure must be genuinely replaced')
    data.update(images)
    data['word/_rels/document.xml.rels'] = xml_bytes(rels)
    core = ET.Element('{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}coreProperties',
                      nsmap={'cp':'http://schemas.openxmlformats.org/package/2006/metadata/core-properties',
                             'dc':'http://purl.org/dc/elements/1.1/'})
    ET.SubElement(core,'{http://purl.org/dc/elements/1.1/}title').text = title
    ET.SubElement(core,'{http://purl.org/dc/elements/1.1/}creator').text = creator
    data['docProps/core.xml'] = xml_bytes(core)
    reachable, pending = set(), ['word/document.xml', 'docProps/core.xml']
    while pending:
        part = pending.pop()
        if part in reachable:
            continue
        if part not in data:
            raise ValueError(f'Referenced part is missing: {part}')
        reachable.add(part)
        root = None
        if part.endswith('.xml'):
            root = ET.fromstring(data[part])
            if ET.QName(root).namespace == NS['w']:
                clean_revision_markup(root)
                if part.startswith('word/header'):
                    from .native_headers import rebuild_header
                    root = (header_builder or rebuild_header)(root, package=data, part=part)
                if part.startswith('word/footer'):
                    from .native_table_footer import rebuild_public_table_footer
                    if not rebuild_public_table_footer(root):footer_fields(root, centered=center_footer)
                else:
                    reject_unsafe_fields(root)
                for node in root.xpath('//w:docVars|//w:mailMerge', namespaces=NS):
                    node.getparent().remove(node)
                data[part] = xml_bytes(root)
        relationship_part = rels_name(part)
        if relationship_part not in data:
            continue
        relationships = ET.fromstring(data[relationship_part])
        used = referenced_ids(root) if root is not None else set()
        for relation in list(relationships):
            kind = relation.get('Type','').rsplit('/',1)[-1]
            keep = (kind in STATIC or relation.get('Id') in used) and kind not in FORBIDDEN
            if relation.get('TargetMode') == 'External':
                if keep:
                    raise ValueError('Student package cannot retain external relationship targets')
                keep = False
            if not keep:
                relationships.remove(relation)
                continue
            pending.append(resolve(part,relation.get('Target')))
        data[relationship_part] = xml_bytes(relationships)
        reachable.add(relationship_part)
    root_rels = ET.fromstring(data['_rels/.rels'])
    for relation in list(root_rels):
        if relation.get('Target').lstrip('/') not in reachable:
            root_rels.remove(relation)
    data['_rels/.rels'] = xml_bytes(root_rels)
    reachable.add('_rels/.rels')
    content_types = ET.fromstring(data['[Content_Types].xml'])
    if images and not any(item.get('Extension') == 'png' for item in content_types):
        ET.SubElement(content_types, '{http://schemas.openxmlformats.org/package/2006/content-types}Default',
            Extension='png', ContentType='image/png')
    for element in list(content_types):
        if element.tag.endswith('Override') and element.get('PartName','').lstrip('/') not in reachable:
            content_types.remove(element)
    data['[Content_Types].xml'] = xml_bytes(content_types)
    reachable.add('[Content_Types].xml')
    return {name: data[name] for name in reachable}, images


def write_package(parts, target):
    with ZipFile(target, 'w', compression=ZIP_DEFLATED) as archive:
        for name in sorted(parts):
            archive.writestr(name, parts[name])
