"""Preserve measured source text lineboxes in a narrowly supported body flow."""
import hashlib
import math
import re
from .native_manifest import digest, source_tree
from .native_baseline import student_source_package
from .native_model import NS, q
from .native_linebox_probe import package, write_package, simple_body_paragraph, make_probe
from .native_linebox_flow import flow_signature, document_columns
from .native_linebox_pdf import unchanged_probe, measured_lineboxes
from services.template_documents.source_conversion import docx_to_pdf

VERSION = 'native-source-lineboxes.v1'


def _paragraph_topology(root):
    result = []
    for node in root.findall('.//w:p', NS):
        result.append(tuple((parent.tag, sum(sibling.tag == parent.tag for sibling in parent.itersiblings(preceding=True)))
                            for parent in [node, *node.iterancestors()] if parent.tag != q('document')))
    return result


def preserve_source_lineboxes(source_original_bytes, candidate_docx, manifest, *,
                              structure_version, profile_digest, converter=docx_to_pdf):
    source_hash = hashlib.sha256(source_original_bytes).hexdigest()
    if (source_hash != manifest.get('source_sha256')
            or digest({k: v for k, v in manifest.items() if k != 'manifest_digest'}) != manifest.get('manifest_digest')
            or type(structure_version) is not int or structure_version < 1
            or not isinstance(profile_digest, str) or not re.fullmatch(r'[0-9a-f]{64}', profile_digest)):
        raise ValueError('NATIVE_LINEBOX_FROZEN_BINDING_INVALID')
    _, original = source_tree(source_original_bytes)
    excluded = {entry['paragraph_id'] for entry in manifest['entries'] if entry['action'] == 'exclude'}
    ids = [pid for pid in original if pid not in excluded]
    if len(ids) != len(set(ids)): raise ValueError('NATIVE_LINEBOX_DUPLICATE_SOURCE_ID')
    source = student_source_package(source_original_bytes, manifest)
    source_files, source_root = package(source)
    files, root = package(candidate_docx)
    if _paragraph_topology(source_root) != _paragraph_topology(root):
        raise ValueError('NATIVE_LINEBOX_PARAGRAPH_TOPOLOGY_CHANGED')
    sources, targets = (value.findall('.//w:p', NS) for value in (source_root, root))
    if len(sources) != len(ids) or len(targets) != len(ids):
        raise ValueError('NATIVE_LINEBOX_PARAGRAPH_COUNT_CHANGED')
    columns = document_columns(source_files, source_root)
    if document_columns(files, root) != columns: raise ValueError('NATIVE_LINEBOX_COLUMN_GEOMETRY_CHANGED')
    if source_root.findall('.//w:tbl', NS) or source_root.xpath('.//a:blip', namespaces=NS):
        from .native_source_flow import preserve_question_flow, SourceFlowError
        binding = {'source_sha256': source_hash, 'manifest_digest': manifest['manifest_digest'],
                   'structure_version': structure_version, 'semantic_profile_digest': profile_digest}
        try:
            result, report = preserve_question_flow(source, candidate_docx, manifest, ids, converter)
        except SourceFlowError as exc:
            exc.report.update(binding)
            raise
        return result, {**report, **binding}
    baseline, source_probe = converter(source), None
    source_marked, source_ids = make_probe(source, ids)
    source_probe = converter(source_marked)
    actual_pdf = converter(candidate_docx)
    actual_marked, actual_ids = make_probe(candidate_docx, ids)
    actual_probe = converter(actual_marked)
    unchanged_probe(baseline, source_probe)
    unchanged_probe(actual_pdf, actual_probe)
    before = measured_lineboxes(source_probe, source_ids, columns, _exact_heights(source_files, sources, ids))
    actual = measured_lineboxes(actual_probe, actual_ids, columns, _exact_heights(files, targets, ids))
    report = {'version': VERSION, 'source_sha256': source_hash, 'manifest_digest': manifest['manifest_digest'],
        'structure_version': structure_version, 'semantic_profile_digest': profile_digest,
        'candidate_sha256_before': hashlib.sha256(candidate_docx).hexdigest(),
        'measurement': 'paragraph_uri_single_flow_text_lineboxes_not_total_flow_frame',
        'grid_tolerance_pt': 0.1, 'glyph_ink_tolerance_pt': 0.5,
        'probe_ink_unchanged': True, 'changed_paragraphs': [], 'skipped_paragraphs': []}
    actions = {entry['paragraph_id']: entry['action'] for entry in manifest['entries']}
    for index, pid in enumerate(ids):
        reason = _skip_reason(index, ids, sources, targets, source_files, files, before, actual, actions)
        if reason:
            report['skipped_paragraphs'].append({'paragraph_id': pid, 'reason': reason}); continue
        delta = max(0.0, before[pid]['linebox_height_pt'] - actual[pid]['linebox_height_pt'])
        twips = math.floor(delta * 20 + 0.5)
        if twips <= 0: continue
        from lxml import etree as ET
        props = targets[index].find('w:pPr', NS)
        if props is None:
            props = ET.Element(q('pPr')); targets[index].insert(0, props)
        spacing = props.find('w:spacing', NS)
        if spacing is None: spacing = ET.SubElement(props, q('spacing'))
        # flow_signature already proved this is exact-spacing with resolved zero before/after.
        spacing.set(q('after'), str(twips))
        report['changed_paragraphs'].append({'paragraph_id': pid, 'added_after_twips': twips,
            'source_line_count': before[pid]['line_count'], 'actual_line_count': actual[pid]['line_count'],
            'source_linebox_height_pt': before[pid]['linebox_height_pt'],
            'actual_linebox_height_pt': actual[pid]['linebox_height_pt']})
    output = write_package(files, root) if report['changed_paragraphs'] else candidate_docx
    report['candidate_sha256_after'] = hashlib.sha256(output).hexdigest()
    report['status'] = 'APPLIED' if report['changed_paragraphs'] else 'NO_SUPPORTED_DELTA'
    return output, report


def _exact_heights(files, paragraphs, ids):
    result = {}
    for pid, paragraph in zip(ids, paragraphs, strict=True):
        if not simple_body_paragraph(paragraph): continue
        try: signature = flow_signature(files, paragraph)
        except ValueError: continue
        if signature is not None: result[pid] = signature[0] / 20
    return result


def _skip_reason(index, ids, sources, targets, source_files, files, before, actual, actions):
    if index + 1 >= len(ids): return 'NO_FOLLOWING_PARAGRAPH'
    if actions.get(ids[index]) != 'replace': return 'NON_REPLACE_ACTION'
    nodes = (sources[index], targets[index], sources[index + 1], targets[index + 1])
    if any(not simple_body_paragraph(node) for node in nodes): return 'UNSUPPORTED_BODY_CONTENT_OR_FOLLOWER'
    if (sources[index].getnext() is not sources[index + 1]
            or targets[index].getnext() is not targets[index + 1]): return 'NON_ADJACENT_BODY_FLOW'
    try:
        signatures = [flow_signature(data, node) for data, node in
                      zip((source_files, files, source_files, files), nodes, strict=True)]
    except ValueError:
        return 'UNRESOLVED_STYLE_CHAIN'
    if (any(value is None for value in signatures) or signatures[0] != signatures[1]
            or signatures[2] != signatures[3]): return 'UNSUPPORTED_FONT_OR_SPACING'
    current, following = ids[index:index + 2]
    frames = [mapping.get(pid) for mapping, pid in
              ((before, current), (actual, current), (before, following), (actual, following))]
    if any(frame is None for frame in frames): return 'MISSING_ANCHOR_MEASUREMENT'
    if any('reason' in frame for frame in frames): return 'UNSUPPORTED_LINEBOX_OR_CROSS_FLOW'
    if (any(abs(frame['line_height_pt'] - signature[0] / 20) > 0.1
            for frame, signature in zip(frames, signatures, strict=True))
            or abs(frames[0]['line_height_pt'] - frames[1]['line_height_pt']) > 0.05
            or abs(frames[2]['line_height_pt'] - frames[3]['line_height_pt']) > 0.05):
        return 'LINEBOX_HEIGHT_NOT_LINEAR_WITH_EXACT_SPACING'
    if any((frames[a]['page'], frames[a]['column']) != (frames[b]['page'], frames[b]['column'])
           for a, b in ((0, 2), (1, 3))): return 'FOLLOWER_CROSS_PAGE_OR_COLUMN'
    return None
