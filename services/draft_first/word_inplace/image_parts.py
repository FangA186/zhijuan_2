"""Carry generated image parts and relationships into the cleaned source package."""
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from services.reference_layout.native_package import resolve

REL = 'http://schemas.openxmlformats.org/package/2006/relationships'


def generated_image_parts(document):
    buffer = BytesIO()
    document.save(buffer)
    with ZipFile(BytesIO(buffer.getvalue())) as archive:
        rel_name = 'word/_rels/document.xml.rels'
        relationships = archive.read(rel_name)
        root = ET.fromstring(relationships)
        parts = {rel_name: relationships, '[Content_Types].xml': archive.read('[Content_Types].xml')}
        for rel in root:
            if rel.get('Type', '').endswith('/image') and rel.get('TargetMode') != 'External':
                name = resolve('word/document.xml', rel.get('Target'))
                parts[name] = archive.read(name)
        return parts


def assert_image_parts(archive, root):
    refs = root.xpath('//*[local-name()="blip"]/@*[local-name()="embed"]')
    if not refs:
        return
    rels = ET.fromstring(archive.read('word/_rels/document.xml.rels'))
    by_id = {r.get('Id'): r for r in rels}
    from PIL import Image
    for rid in refs:
        rel = by_id.get(rid)
        if rel is None or rel.get('TargetMode') == 'External' or not rel.get('Type', '').endswith('/image'):
            raise ValueError('题图引用关系缺失或不安全')
        name = resolve('word/document.xml', rel.get('Target'))
        if name not in archive.namelist():
            raise ValueError('题图文件未打包')
        with Image.open(BytesIO(archive.read(name))) as image:
            image.verify()
