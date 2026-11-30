"""Compile semantic template-container proposals without question-number matching."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from .template_inventory import inventory_from_document, source_elements
from .template_source_safety import open_source_docx
from .layout_versions import RENDERER_VERSION
from .template_fonts import VERSION as FONT_VERSION

SCHEMA = Path(__file__).resolve().parents[2] / 'contracts/draft-container-binding-v1.schema.json'


def compile_container_binding(source, content, proposal):
    Draft202012Validator(json.loads(SCHEMA.read_text())).validate(proposal)
    document = open_source_docx(source)
    inventory = inventory_from_document(source, document)
    if proposal['source_sha256'] != inventory['source_sha256']:
        raise ValueError('模板来源已改变')
    blocks = {b['block_id']: b for b in inventory['blocks']}
    elements, _ = source_elements(document)
    dispositions = proposal['source_blocks']
    if len(dispositions) != len(blocks) or {e['block_id'] for e in dispositions} != set(blocks):
        raise ValueError('源模板区块必须逐项分类且不得重复')
    kinds = {e['block_id']: e['role'] for e in dispositions}
    for entry in dispositions:
        block = blocks[entry['block_id']]
        if entry['role'] in {'header', 'section_frame', 'scoreboard'}:
            from .template_source_safety import validate_frame_objects
            validate_frame_objects(elements[entry['block_id']])
            if block['image_count']:
                raise ValueError(f"{entry['block_id']}: 固定框架图片尚需独立装饰资产绑定")
            expected = {p['paragraph_id'] for p in block['paragraphs']}
            actual = [f['paragraph_id'] for f in entry['fields']]
            if set(actual) != expected or len(actual) != len(expected):
                raise ValueError(f"{entry['block_id']}: 框架文字未完整分类")
        elif entry['fields']:
            raise ValueError('只允许固定框架声明字段')
        if entry['role'] == 'body_style' and (block['kind'] != 'p' or block['image_count']
                                             or block['has_section_break'] or len(block['paragraphs']) != 1):
            raise ValueError('正文样式必须来自无图片/分节的普通段落')
    roots = [n['node_id'] for n in sorted(content['nodes'], key=lambda n: n.get('order', 0))
             if n['kind'] == 'section' and n['parent_id'] is None]
    if any(n['kind'] == 'section' and n['parent_id'] is not None for n in content['nodes']):
        raise ValueError('嵌套章节尚需独立容器绑定')
    targets = proposal['sections']
    if [t['node_id'] for t in targets] != roots:
        raise ValueError('当前章节必须按内容顺序完整绑定，不能按旧题号替换')
    score_frames = {e['block_id'] for e in dispositions if e['role'] == 'section_frame'
                    and any(f['field'] == 'score_label' for f in e['fields'])}
    section_indexes = []
    for target in targets:
        if kinds.get(target['frame_block_id']) != 'section_frame':
            raise ValueError('章节缺少已分类评分/标题框架')
        if kinds.get(target['body_style_block_id']) != 'body_style':
            raise ValueError('章节缺少可信正文样式来源')
        if score_frames and target['frame_block_id'] not in score_frames:
            raise ValueError('源模板有大题评分框，当前章节不能仅用普通任务标题替代；请选择含score_label的section_frame')
        section_indexes.append(target['section_index'])
        frame = next(e for e in dispositions if e['block_id'] == target['frame_block_id'])
        if sum(f['field'] == 'section_title' for f in frame['fields']) != 1:
            raise ValueError('章节框架需要唯一标题字段')
    if section_indexes != sorted(section_indexes) or set(section_indexes) != set(range(inventory['section_count'])):
        raise ValueError('多分节必须完整、按源顺序绑定到当前章节')
    if not any(e['role'] == 'header' for e in dispositions):
        raise ValueError('模板题头未绑定')
    from .template_grid import validate_answer_frames
    validate_answer_frames(content, proposal, inventory)
    result = {'schema_version': 1, 'renderer': RENDERER_VERSION, 'font_profile_version': FONT_VERSION,
              'content_revision': content['revision'], 'proposal': deepcopy(proposal),
              'content_hash': sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()}
    from .source_typography import document_typography
    result['typography'] = document_typography(document, proposal)
    result['binding_hash'] = sha256(json.dumps(result, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return result
