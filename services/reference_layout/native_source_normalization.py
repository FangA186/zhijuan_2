"""Independent legacy-preview artifact; original bytes and native rules stay intact."""
from io import BytesIO
import hashlib
import posixpath
import time
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree as ET
from PIL import Image

from .native_manifest import source_tree
from .native_model import NS, q
from .native_source_normalization_shapes import equation_preview, image_drawing, preserved_textboxes, WP
from services.template_documents.source_vector import vector_kind, vector_png


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normalize_native_source(source, *, rasterize=vector_png, deadline=None):
    """Return private DOCX+provenance, never automatic native/visual approval."""
    root, paragraphs = source_tree(source)
    protected = [ET.tostring(node) for node in root.xpath('//w:pPr|//w:rPr|//w:tblPr|//w:trPr|//w:tcPr|//w:sectPr', namespaces=NS)]
    deadline = deadline or time.monotonic() + 300
    original_paragraphs = [ET.tostring(node) for node in paragraphs.values()]
    text_hashes = [sha(''.join(node.itertext()).encode()) for node in paragraphs.values()]
    textboxes = preserved_textboxes(root, strip_editing_cache=True)
    with ZipFile(BytesIO(source)) as package:
        entries = {name: package.read(name) for name in package.namelist()}
    relpath = 'word/_rels/document.xml.rels'
    rels = ET.fromstring(entries[relpath], ET.XMLParser(resolve_entities=False, no_network=True))
    relations = {node.get('Id'): node for node in rels}
    if len(relations) != len(rels): raise ValueError('NORMALIZATION_DUPLICATE_RELATION')
    def media(rid, prefix='word/media/'):
        relation = relations.get(rid)
        if relation is None or relation.get('TargetMode') == 'External':
            raise ValueError('NORMALIZATION_UNTRUSTED_RELATION')
        target = posixpath.normpath('word/' + relation.get('Target', ''))
        if not target.startswith(prefix) or target not in entries:
            raise ValueError('NORMALIZATION_UNTRUSTED_RELATION')
        return relation, target, entries[target]
    provenance, converted = [], {}
    def raster(rid):
        relation, target, data = media(rid)
        if rid in converted: return converted[rid]
        if vector_kind(data):
            png = rasterize(data, deadline)
            with Image.open(BytesIO(png)) as image:
                if image.format != 'PNG' or image.width * image.height > 40_000_000:
                    raise ValueError('NORMALIZATION_RASTER_INVALID')
                image.verify()
            new_target = 'word/media/normalized-' + sha(data) + '.png'
            if new_target in entries and entries[new_target] != png:
                raise ValueError('NORMALIZATION_MEDIA_COLLISION')
            entries[new_target] = png
            relation.set('Target', new_target.removeprefix('word/'))
            record = {'relationship_id': rid, 'original_media_sha256': sha(data),
                'normalized_media_sha256': sha(png), 'disposition': 'VECTOR_PREVIEW_TO_PNG'}
        else:
            with Image.open(BytesIO(data)) as image:
                if image.format not in {'PNG', 'JPEG'}: raise ValueError('NORMALIZATION_IMAGE_UNSUPPORTED')
                image.verify()
            png, record = data, {'relationship_id': rid, 'original_media_sha256': sha(data),
                'normalized_media_sha256': sha(data), 'disposition': 'RASTER_PRESERVED'}
        converted[rid] = (png, record)
        return converted[rid]
    next_id = max([int(node.get('id', '0')) for node in root.iter('{%s}docPr' % WP)] or [0]) + 1
    removed = set()
    for identifier, paragraph in paragraphs.items():
        runs = paragraph.findall(q('r'))
        for node in list(paragraph.iter(q('object'))):
            if node.getparent().tag != q('r'): raise ValueError('NORMALIZATION_OBJECT_ANCHOR_UNSUPPORTED')
            rid, ole_rid, extent = equation_preview(node, drawing_id=next_id)
            _, target, payload = media(ole_rid, 'word/embeddings/')
            png, record = raster(rid)
            run = node.getparent(); run_index = runs.index(run) + 1 if run in runs else None
            if not run_index: raise ValueError('NORMALIZATION_OBJECT_RUN_UNSUPPORTED')
            drawing = image_drawing(png, rid, extent, next_id); drawing.tail = node.tail
            run.replace(node, drawing); next_id += 1
            provenance.append({**record, 'paragraph_id': identifier, 'run_index': run_index,
                'extent_emu': extent, 'original_ole_sha256': sha(payload),
                'ole_relationship_id': ole_rid, 'ole_executed': False})
            removed.add(ole_rid)
        for rid in paragraph.xpath('.//a:blip/@r:embed', namespaces=NS):
            if rid in converted: continue
            _, record = raster(rid)
            if record['disposition'] != 'RASTER_PRESERVED':
                provenance.append({**record, 'paragraph_id': identifier})
    if any(rid in root.xpath('//@r:id|//@r:embed|//@r:link', namespaces=NS) for rid in removed):
        raise ValueError('NORMALIZATION_OLE_STILL_REFERENCED')
    for rid in removed:
        relation = relations[rid]
        target = posixpath.normpath('word/' + relation.get('Target', ''))
        rels.remove(relation); entries.pop(target, None)
    types = ET.fromstring(entries['[Content_Types].xml'])
    for item in list(types):
        if item.get('PartName', '').lstrip('/').startswith('word/embeddings/'):
            if item.get('PartName').lstrip('/') not in entries: types.remove(item)
    if not any(item.get('Extension') == 'png' for item in types):
        ET.SubElement(types, '{http://schemas.openxmlformats.org/package/2006/content-types}Default',
            Extension='png', ContentType='image/png')
    entries.update({'word/document.xml': ET.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True),
        relpath: ET.tostring(rels), '[Content_Types].xml': ET.tostring(types)})
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as package:
        for name, data in entries.items(): package.writestr(name, data)
    normalized = output.getvalue(); after_root, after = source_tree(normalized)
    if protected != [ET.tostring(node) for node in after_root.xpath('//w:pPr|//w:rPr|//w:tblPr|//w:trPr|//w:tcPr|//w:sectPr', namespaces=NS)]:
        raise ValueError('NORMALIZATION_PROTECTED_GEOMETRY_CHANGED')
    if list(after) != list(paragraphs) or text_hashes != [sha(''.join(node.itertext()).encode()) for node in after.values()]:
        raise ValueError('NORMALIZATION_PARAGRAPH_ID_OR_TEXT_CHANGED')
    changed = [identifier for identifier, before in zip(paragraphs, original_paragraphs)
        if before != ET.tostring(after[identifier])]
    manifest = {'schema_version': 1, 'validator': 'native-source-normalization.prototype.v1',
        'original_sha256': sha(source), 'normalized_sha256': sha(normalized),
        'objects': provenance, 'preserved_textboxes': textboxes, 'paragraph_count': len(after),
        'changed_paragraph_ids': changed, 'paragraph_ids':list(after),
        'paragraph_text_sha256':text_hashes, 'protected_properties_sha256':sha(b''.join(protected)), 'paragraph_ids_and_text_preserved': True, 'paragraph_run_table_section_properties_preserved': True,
        'visual_status': 'NOT_RUN', 'native_admission': 'REVIEW', 'accepted': False}
    return normalized, manifest
