"""Compile and validate a word_inplace_v1 plan from trusted source structure."""
import json
from hashlib import sha256
from pathlib import Path
from jsonschema import Draft202012Validator
from .errors import InplaceUnsupported
from .inventory import read_source
from .ranges import section_spans, SpanError
from .metadata import detect
from .page_fields import plan_fields, apply_fields, expected_hashes
from .evidence import option_evidence, owned_objects, coverage, footer_parts
from .values import metadata_values
from .typography import typography
from .guard import assert_supported_source
from .safety import classify_frame
from .header_footer import audit_header_footer
from .styles import extract_styles

SCHEMA = Path(__file__).resolve().parents[3] / 'contracts/word-inplace-v1.schema.json'
# Safety rules are part of this identity, even when safe output bytes do not change.
RENDERER = 'word-inplace-v1.20261120.1'


def _frame_block_ids(index, spans, fields):
    metadata = {field['block_id'] for field in fields}
    headings = {section['heading_block_id'] for section in spans['sections']}
    ranges = {block_id for section in spans['sections'] for question in section['questions']
              for block_id in question['block_ids']}
    return [block['block_id'] for block in index['blocks']
            if block['block_id'] not in metadata | headings | ranges]


def compile_inplace_plan(source, content, spec, scoring=None, proposal=None):
    index = read_source(source)
    try:
        spans = section_spans(index, content)
    except SpanError as exc:
        raise InplaceUnsupported([{'block_id': 'sections', 'reason': str(exc)}]) from exc
    assert_supported_source(index, content, spans)
    from services.draft_first.paper_delivery import PAPER_ONLY, delivery_mode
    header = detect(index, content, paper_only=delivery_mode(spec or {}) == PAPER_ONLY)
    if header['unsupported']:
        raise InplaceUnsupported(header['unsupported'])
    suffix = next((field['source_text'].strip() for field in header['fields']
                   if field['field'] == 'title_suffix'), '')
    source_title = next(field['source_text'].strip() for field in header['fields']
                        if field['field'] == 'title')
    frame = classify_frame(index, _frame_block_ids(index, spans, header['fields']))
    audit = audit_header_footer(source, index, [suffix, content['title']])
    counts = {'sections': len(spans['sections']),
              'questions': sum(len(item['questions']) for item in spans['sections'])}
    footers = {name: raw for name, raw in footer_parts(source, index).items()
               if name in audit['parts']}
    operations = plan_fields(footers)
    updated_footers = apply_fields(footers, operations)
    fields = [{**field, **metadata_values(field, content, spec, counts, scoring, suffix,
                                          index['source_sha256'], source_title)}
              for field in header['fields']]
    sections_out = [{'node_id': section['node_id'],
                     'heading_block_id': section['heading_block_id'],
                     'heading_paragraph_id': section['heading_paragraph_id'],
                     'heading_number': section['heading_number'],
                     'preamble_block_ids': section['preamble_block_ids'],
                     'questions': [{'node_id': question['node_id'],
                                    'number': question['number'],
                                    'block_ids': question['block_ids'],
                                    'owned': owned_objects(index, question['block_ids']),
                                    'styles': extract_styles(index, question['block_ids'])}
                                   for question in section['questions']]}
                    for section in spans['sections']]
    rows = coverage(index, sections_out, fields, frame)
    author_notice = next((field['notice'] for field in fields
                          if field['field'] == 'author' and field.get('notice')), None)
    pending = [{'field': 'author', 'reason': author_notice}] if author_notice else []
    warnings = [item['reason'] for item in pending]
    if any('customxml' in name.lower() for name in index['package']['forbidden_parts']):
        warnings.append('源卷含customXml等非公开部件，学生文件已移除')
    plan = {'schema_version': 1, 'strategy': 'word_inplace_v1', 'renderer': RENDERER,
            'source_sha256': index['source_sha256'], 'content_revision': content['revision'],
            'spec_revision': (spec or {}).get('revision'),
            'header_author': ((spec or {}).get('paper_header') or {}).get('author'),
            'counts': counts,
            'metadata': {'fields': fields, 'unsupported': [], 'pending': pending},
            'sections': sections_out, 'coverage': rows,
            'preserve': {'block_ids': [row['block_id'] for row in rows
                                       if row['action'] == 'preserve'],
                         'remove_block_ids': [row['block_id'] for row in rows
                                              if row['action'] == 'remove'],
                         'updated_block_ids': [row['block_id'] for row in rows
                                               if row['action'] in {'metadata', 'heading'}],
                         'block_fingerprints': {block['block_id']: block['fingerprint']
                                                for block in index['blocks']},
                         'footer_hashes': expected_hashes(updated_footers),
                         'header_hashes': {name: digest for name, digest
                                           in index['header_hashes'].items()
                                           if name in audit['parts']}},
            'header_footer': {'parts': audit['parts'], 'titles': audit['titles'],
                              'audit': 'header-footer-v2'},
            'page_fields': {'action': 'update_fields' if operations else 'preserve',
                            'parts': index['package']['footers'],
                            'operations': operations,
                            'pending': '页脚共页数已改为NUMPAGES公式，需WPS打开更新字段后核对' if operations
                            else '页脚共页数为源卷缓存，需在WPS更新字段后核对'},
            'option_evidence': option_evidence(index, spans['sections']),
            'typography': typography(source, proposal, header, sections_out, index),
            'unsupported': [],
            'warnings': warnings}
    validate_plan(plan, index, content)
    plan['plan_hash'] = sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False,
                                          default=str).encode()).hexdigest()
    return plan


def validate_plan(plan, index, content):
    Draft202012Validator(json.loads(SCHEMA.read_text())).validate(plan)
    if plan['source_sha256'] != index['source_sha256']:
        raise ValueError('源Word已改变，原位替换计划过期')
    nodes = {node['node_id']: node for node in content['nodes']}
    seen_questions, occupied = [], set()
    for section in plan['sections']:
        for question in section['questions']:
            node = nodes.get(question['node_id'])
            if not node or node['kind'] != 'question' or node['parent_id'] != section['node_id']:
                raise ValueError('替换题组与当前公开题目不一致')
            if question['node_id'] in seen_questions:
                raise ValueError('同一新题被重复输出')
            seen_questions.append(question['node_id'])
            overlap = occupied & set(question['block_ids'])
            if overlap:
                raise ValueError('源题组范围重叠：' + ','.join(sorted(overlap)))
            occupied |= set(question['block_ids'])
    expected = {node['node_id'] for node in content['nodes'] if node['kind'] == 'question'}
    if set(seen_questions) != expected:
        raise ValueError('当前题目未全部有替换范围')
    actions = {row['block_id']: row['action'] for row in plan['coverage']}
    if set(actions) != {block['block_id'] for block in index['blocks']}:
        raise ValueError('源区块未按计划全部分类')
    if any(action == 'remove' for action in actions.values()):
        if not plan['preserve']['remove_block_ids']:
            raise ValueError('剔除区块未记录')
    hashes = plan['preserve']['block_fingerprints']
    for block in index['blocks']:
        if hashes.get(block['block_id']) != block['fingerprint']:
            raise ValueError('源区块指纹不一致：' + block['block_id'])
