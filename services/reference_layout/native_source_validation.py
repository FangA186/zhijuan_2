"""Mechanical source capability report; semantic correctness stays REVIEW."""
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .native_headers import rebuild_header
from .native_model import NS
from .native_text import footer_fields

RENDERER_VERSION = 'zhijuan.native_public.v1'


def validate_source_package(source):
    dispositions = []
    with ZipFile(BytesIO(source)) as archive:
        package = {name: archive.read(name) for name in archive.namelist()}
        for name in archive.namelist():
            if not name.endswith('.xml'):
                continue
            if not name.startswith(('word/header', 'word/footer')):
                continue
            root = ET.fromstring(archive.read(name), parser=ET.XMLParser(resolve_entities=False, no_network=True))
            if name.startswith('word/header'):
                rebuilt = rebuild_header(root, package=package, part=name)
                action = ('SOURCE_PROVEN_PUBLIC_SEALING_STRIP' if rebuilt.findall('.//w:drawing', NS)
                          else 'REBUILD_GEOMETRY_AND_SYSTEM_LABELS')
            else:
                footer_fields(root)
                action = 'REBUILD_PUBLIC_PAGE_FIELDS'
            dispositions.append({'part': name, 'disposition': action})
    return {'renderer_version': RENDERER_VERSION,
        'package_parts': dispositions, 'source_content_policy': 'EXHAUSTIVE_REPLACE_BLANK_EXCLUDE',
        'original_images_policy': 'REPLACE_OR_EXCLUDE_ONLY', 'semantic_review': 'REVIEW',
        'answer_boundary_review': 'REVIEW', 'publication_approved': False}
