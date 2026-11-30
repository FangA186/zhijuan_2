"""Compile source-anchored bindings; missing semantic mappings fail closed.

Input mappings are created by the trusted template service, never by an author.
This module verifies fingerprints and completeness; it does not certify a template.
"""
import hashlib
import json
from io import BytesIO
from zipfile import ZipFile

from lxml import etree as ET

from .native_model import NS, parts, q, own_nodes
from .native_selectors import validate_source_selector


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(',', ':')).encode()).hexdigest()


def source_tree(source):
    with ZipFile(BytesIO(source)) as package:
        names = package.namelist()
        if (len(names) != len(set(names)) or len(names) > 2000
                or sum(item.file_size for item in package.infolist()) > 80 * 1024 * 1024
                or any(name.startswith('/') or '..' in name.split('/') for name in names)):
            raise ValueError('NATIVE_PACKAGE_LIMIT_OR_PATH_INVALID')
        root = ET.fromstring(package.read('word/document.xml'),
            parser=ET.XMLParser(resolve_entities=False, no_network=True))
    return root, {f'xml-p{index}': node for index, node in enumerate(root.iter(q('p')), 1)}


def compile_native_manifest(source, structure, bindings, *, student_section_id=None, preserve_all_sections=False):
    """Bind explicit per-paragraph semantic roles to the immutable source.

    Each binding has paragraph_id, action (replace/blank/exclude), and selectors
    for every inline text part. Image selectors pair source rIds with public atoms.
    No source prose, answer payload, run lengths or fixed question count is used.
    """
    if type(preserve_all_sections) is not bool or (preserve_all_sections and student_section_id is not None):
        raise ValueError('NATIVE_SECTION_POLICY_INVALID')
    if preserve_all_sections and any(entry.get('action') == 'exclude' for entry in bindings):
        raise ValueError('NATIVE_PRESERVE_SECTIONS_CANNOT_EXCLUDE')
    root, paragraphs = source_tree(source)
    from .native_textboxes import textbox_mirrors, guard_holder
    mirrors = textbox_mirrors(root)
    ids = {node: identifier for identifier, node in paragraphs.items()}
    entries, used = [], set()
    for binding in bindings:
        identifier = binding['paragraph_id']
        if identifier in used or identifier not in paragraphs:
            raise ValueError('NATIVE_SOURCE_ANCHOR_INVALID')
        used.add(identifier)
        node = paragraphs[identifier]
        action = binding['action']
        if action not in {'replace', 'blank', 'exclude'}:
            raise ValueError('NATIVE_SOURCE_ACTION_UNSUPPORTED')
        guard_holder(node, action)
        if node in mirrors and (action != 'replace' or binding.get('selectors') or binding.get('images')):
            raise ValueError('NATIVE_TEXTBOX_MIRROR_BINDING_INVALID')
        if node in set(mirrors.values()) and action != 'replace':
            raise ValueError('NATIVE_TEXTBOX_CANONICAL_MUST_REPLACE')
        selectors = binding.get('selectors', [])
        if action in {'blank', 'exclude'} and not binding.get('images') and selectors and all(value is None for value in selectors):
            selectors = []  # Equivalent empty binding; the source proposal remains immutable.
        images = binding.get('images', {})
        from .native_image_groups import group_parts
        for rid, value in images.items():
            if isinstance(value, list): group_parts(source, node, rid, value)
        if action == 'replace' and node not in mirrors and len(selectors) != len(parts(node)):
            raise ValueError('NATIVE_INLINE_BINDING_REQUIRED')
        fixed = {}
        if action == 'replace' and node not in mirrors:
            from .native_fixed_option_labels import fixed_option_labels
            fixed = fixed_option_labels(node, selectors, images, structure)
            validate_source_selector(node, selectors)
        rids = [n.get('{'+NS['r']+'}embed') for n in own_nodes(node, './/a:blip')]
        if action != 'exclude' and set(rids) != set(images):
            raise ValueError('NATIVE_IMAGE_BINDING_REQUIRED')
        if action != 'replace' and (selectors or images):
            raise ValueError('NATIVE_EXCLUSION_HAS_CONTENT')
        entries.append({'paragraph_id': identifier, 'action': action,
            'selectors': selectors, 'images': images,
            **({'mirror_of': ids[mirrors[node]]} if node in mirrors else {}),
            **({'fixed_option_labels': fixed} if fixed else {}),
            'answer_space_for': binding.get('answer_space_for'),
            'node_hash': hashlib.sha256(ET.tostring(node)).hexdigest()})
    required = {identifier for identifier, node in paragraphs.items()
        if own_nodes(node, './/w:t|.//a:blip|.//w:txbxContent')}
    if required - used:
        raise ValueError('NATIVE_SOURCE_UNMAPPED')
    if root.xpath('//w:altChunk|//w:object|//w:footnoteReference|//w:endnoteReference', namespaces=NS):
        raise ValueError('NATIVE_SOURCE_OBJECT_UNSUPPORTED')
    if student_section_id is not None:
        section_node = paragraphs.get(student_section_id)
        if section_node is None or len(section_node.xpath('./w:pPr/w:sectPr', namespaces=NS)) != 1:
            raise ValueError('NATIVE_STUDENT_SECTION_ANCHOR_INVALID')
    elif not preserve_all_sections and root.xpath('//w:pPr/w:sectPr', namespaces=NS):
        raise ValueError('NATIVE_STUDENT_SECTION_ANCHOR_REQUIRED')
    from .native_source_validation import validate_source_package
    validation = validate_source_package(source)
    value = {'schema_version': 1, 'compiler': 'zhijuan.native_manifest.v1',
        'source_sha256': hashlib.sha256(source).hexdigest(),
        'structure_digest': digest(structure), 'student_section_id': student_section_id,
        'source_validation': validation, 'entries': entries,
        **({'section_policy': 'PRESERVE_ALL_SOURCE_SECTIONS'} if preserve_all_sections else {})}
    return {**value, 'manifest_digest': digest(value)}


def validate_manifest(source, structure, manifest):
    value = {key: item for key, item in manifest.items() if key != 'manifest_digest'}
    if digest(value) != manifest.get('manifest_digest'):
        raise ValueError('NATIVE_MANIFEST_CHANGED')
    policy = manifest.get('section_policy')
    if policy is not None and policy != 'PRESERVE_ALL_SOURCE_SECTIONS':
        raise ValueError('NATIVE_SECTION_POLICY_INVALID')
    rebuilt = compile_native_manifest(source, structure, manifest['entries'],
        student_section_id=manifest.get('student_section_id'),
        preserve_all_sections=policy == 'PRESERVE_ALL_SOURCE_SECTIONS')
    if rebuilt != manifest:
        raise ValueError('NATIVE_MANIFEST_SOURCE_OR_STRUCTURE_CHANGED')


def native_source_inventory(source):
    """Give private parser only existing OOXML anchors, never invented geometry.

    Semantic proposals must cite these IDs. Text order around images is explicit;
    no source wording or answer strings enter the author-facing public contract.
    """
    root, paragraphs = source_tree(source)
    from .native_textboxes import textbox_mirrors
    mirrors = textbox_mirrors(root)
    ids = {node: identifier for identifier, node in paragraphs.items()}
    from .native_fixed_option_labels import source_fixed_option_candidates
    return {'source_sha256': hashlib.sha256(source).hexdigest(), 'paragraphs': [
        {'paragraph_id': identifier, 'inline_text_parts': 0 if node in mirrors else len(parts(node)),
         **({'mirror_of': ids[mirrors[node]]} if node in mirrors else {}),
         'holds_textbox': bool(own_nodes(node, './/w:txbxContent')),
         'source_fixed_option_labels': source_fixed_option_candidates(node),
         'image_relationship_ids': [n.get('{'+NS['r']+'}embed') for n in own_nodes(node, './/a:blip')],
         'has_section_geometry': bool(node.xpath('./w:pPr/w:sectPr', namespaces=NS)),
         'has_source_content': bool(own_nodes(node, './/w:t|.//a:blip|.//w:txbxContent'))}
        for identifier, node in paragraphs.items()],
        'header_binding_required': bool(root.xpath('//w:headerReference', namespaces=NS))}
