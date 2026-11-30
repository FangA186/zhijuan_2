"""Derive student page targets by actually converting the bounded private source."""
import copy
from io import BytesIO
from zipfile import ZipFile

from lxml import etree as ET
from PIL import Image

from .native_manifest import source_tree
from .native_model import NS, q
from .native_package import sanitized, write_package, resolve
from .native_text import clean_revision_markup


def student_source_package(source, manifest, structure=None):
    root, paragraphs = source_tree(source)
    if structure is not None:
        from .native_student_envelope import student_envelope, remove_appendix
        remove_appendix(root, paragraphs, student_envelope(root, paragraphs, manifest, structure))
    section_id = manifest.get('student_section_id')
    geometry = (copy.deepcopy(paragraphs[section_id].find('w:pPr/w:sectPr', NS))
        if section_id else copy.deepcopy(root.find('w:body/w:sectPr', NS)))
    for entry in manifest['entries']:
        if entry['action'] == 'exclude':
            node = paragraphs[entry['paragraph_id']]
            node.getparent().remove(node)
    if geometry is None:
        raise ValueError('NATIVE_SOURCE_GEOMETRY_MISSING')
    # Match render_native_public: only an explicit student section selects one
    # geometry. Otherwise every original section/column boundary is authoritative.
    if section_id:
        for boundary in root.xpath('//w:sectPr', namespaces=NS):
            boundary.getparent().remove(boundary)
        root.find('w:body', NS).append(geometry)
    clean_revision_markup(root)
    rids = set(root.xpath('//a:blip/@r:embed', namespaces=NS))
    replacements = {}
    with ZipFile(BytesIO(source)) as archive:
        relationships = ET.fromstring(archive.read('word/_rels/document.xml.rels'))
        for relation in relationships:
            rid = relation.get('Id')
            if rid not in rids:
                continue
            if relation.get('TargetMode') == 'External':
                raise ValueError('NATIVE_SOURCE_IMAGE_EXTERNAL')
            data = archive.read(resolve('word/document.xml', relation.get('Target')))
            with Image.open(BytesIO(data)) as picture:
                if picture.width * picture.height > 40_000_000:
                    raise ValueError('NATIVE_SOURCE_IMAGE_TOO_LARGE')
                output = BytesIO()
                picture.convert('RGB').save(output, format='PNG')
                replacements[rid] = output.getvalue()
    package, _ = sanitized(BytesIO(source), root, replacements,
        expected_image_count=len(rids), title='Private source geometry baseline', creator='知卷源版式核验')
    output = BytesIO()
    write_package(package, output)
    return output.getvalue()
