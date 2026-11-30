"""Materialize public drawing primitives before accepting a draft, with no model I/O."""
from copy import deepcopy
from hashlib import sha256
import re
from uuid import UUID, uuid5
from services.scientific_diagrams_schema import spec_schema
from services.scientific_diagrams_render import render_scientific
from .validation import schema_validate

NAMESPACE = UUID('585c5106-9ac9-4d5c-b4cd-1fe8e4741881')


def drawing_schema():
    return {'type': 'array', 'maxItems': 80, 'items': {'type': 'object',
        'additionalProperties': False, 'required': ['node_id', 'parent_id', 'order', 'spec'],
        'properties': {'node_id': {'type': 'string', 'pattern': '^[A-Za-z0-9_-]{1,80}$'},
            'parent_id': {'type': 'string', 'minLength': 1, 'maxLength': 200},
            'order': {'type': 'integer', 'minimum': 0}, 'spec': spec_schema()}}}


def prepare_drawings(payload):
    """Return public paper and internal PNGs; never accept paths, URLs or executable SVG."""
    paper = deepcopy(payload['paper'])
    drawings = payload.get('diagrams', [])
    schema_validate(drawings, drawing_schema())
    nodes = {n['node_id']: n for n in paper['nodes']}
    if len(nodes) != len(paper['nodes']):
        raise ValueError('配图前发现重复节点身份')
    if any((n.get('asset') or {}).get('asset_id', '').startswith('diagram-')
           for n in nodes.values()):
        raise ValueError('新配图必须通过diagrams生成，不能伪造资产引用')
    files = []
    for drawing in drawings:
        parent = nodes.get(drawing['parent_id'])
        if not parent or parent['kind'] not in {'question', 'subquestion', 'shared_material'}:
            raise ValueError('配图必须关联当前题目或材料节点')
        if drawing['node_id'] in nodes:
            raise ValueError('配图节点身份重复')
        raw, _ = render_scientific(drawing['spec'])
        labels = [e['text'] for e in drawing['spec']['elements'] if e['type'] == 'text']
        alt = '题目配图' + ('：' + '、'.join(labels) if labels else '')
        digest = sha256(raw).hexdigest()
        asset_id = 'diagram-' + digest
        node = {'node_id': drawing['node_id'], 'parent_id': parent['node_id'],
            'kind': 'image', 'order': drawing['order'], 'number_label': None,
            'text': '', 'source_refs': [], 'asset': {'asset_id': asset_id,
                'sha256': digest, 'media_type': 'image/png', 'alt_text': alt}}
        paper['nodes'].append(node)
        nodes[node['node_id']] = node
        files.append({'asset_id': asset_id, 'sha256': digest, 'data': raw})
    return paper, files


def assert_figure_references(paper):
    """Explicit figure references cannot be silently accepted without a bound image."""
    nodes = {n['node_id']: n for n in paper['nodes']}
    covered = set()
    for node in nodes.values():
        if node['kind'] != 'image' or not node.get('asset'):
            continue
        parent = node['parent_id']
        while parent is not None:
            covered.add(parent)
            parent = nodes[parent]['parent_id']
    for node in nodes.values():
        if node['kind'] in {'question', 'subquestion', 'shared_material'} and re.search(
                r'如图|下图|图中所示|见图|图所示', node['text']):
            # A subquestion may refer to its shared parent figure.
            if node['node_id'] not in covered and node['parent_id'] not in covered:
                raise ValueError('题面引用图片但缺少关联配图：' + node['node_id'])


def save_drawings(sid, files, store):
    registry = {}
    for file in files:
        if sha256(file['data']).hexdigest() != file['sha256']:
            raise ValueError('配图内容校验失败')
        stored = store.save('draft-diagrams-' + sid, 'figure.png', file['data'],
                            asset_id=str(uuid5(NAMESPACE, sid + file['sha256'])))
        registry[file['asset_id']] = {'storage_key': stored['storage_key'],
                                      'sha256': file['sha256'], 'media_type': 'image/png'}
    return registry


def current_figure_ids(document):
    return [n["asset"]["asset_id"] for n in document["nodes"]
            if n["kind"] == "image" and n.get("asset")
            and n["asset"]["asset_id"].startswith("diagram-")]
