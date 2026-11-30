"""Frozen answer-free diagram shape and trusted materialization checks."""
import json
from services.workbench.native_asset_semantics import validate_asset_semantics


def safe_semantics(item):
    fields = {'diagram_kind', 'diagram_shape'} & set(item)
    if not fields:
        if item['type'] == 'asset':
            raise ValueError('NATIVE_ASSET_SEMANTICS_REQUIRED')
        return {}
    if item['type'] != 'asset':
        raise ValueError('NATIVE_ASSET_SEMANTICS_INVALID')
    value = {key: item[key] for key in fields}
    return validate_asset_semantics({'q/prompt/0': value},
        [{'images': {'image': 'q/prompt/0'}}], {'q': 'slot'})['q/prompt/0']


def skeleton(requirement):
    kind, shape = requirement['diagram_kind'], requirement['diagram_shape']
    if requirement.get('native_blank_grid',{}).get('kind')=='hanzi':
        from services.reference_layout.native_blank_grids import hanzi_grid_spec
        return {'type':'diagram','spec':hanzi_grid_spec()}
    if kind == 'scientific':
        from services.scientific_diagrams import canvas_for_ratio
        width, height = canvas_for_ratio(shape['aspect_ratio'])
        spec = {'kind': kind, 'family': shape['family'], 'width': width, 'height': height,
            'panel_count': shape['panel_count'], 'elements': [
                {'type': 'line', 'panel': i, 'points': [[16, 16+i*10], [width-16, 16+i*10]]}
                for i in range(shape['panel_count'])]}
    elif kind == 'pinyin':
        spec = {'kind': kind, 'syllables': ['xīn'] * shape['syllable_count'],
                'blank_count': shape['blank_count']}
    elif kind == 'dialogue':
        spec = {'kind': kind, 'left': '创作新题公开话语', 'right': '创作新题公开话语'}
    else:
        spec = {'kind': kind, 'nodes': [{'id': f'n{i}', 'text': '' if i < shape['blank_node_count'] else '新题节点',
                'blank': i < shape['blank_node_count']} for i in range(shape['node_count'])],
                'edges': [{'from': f'n{a}', 'to': f'n{b}'} for a, b in shape['edges']]}
    return {'type': 'diagram', 'spec': spec}


def asset_shape_matches(block, requirement):
    from services import diagram_assets
    if not diagram_assets.diagram_asset_matches(block['asset_id'], block['alt']):
        return False
    try:
        metadata = json.loads((diagram_assets.ASSET_DIR / f"{block['asset_id']}.json").read_text())
        spec = metadata['spec']
        kind, shape = requirement['diagram_kind'], requirement['diagram_shape']
        if spec['kind'] != kind:
            return False
        if kind == 'scientific':
            from .student_native_readability import figure_failure
            if figure_failure(block, requirement): return False
            return (spec['family'] == shape['family'] and spec['panel_count'] == shape['panel_count']
                and round(spec['width'] / spec['height'], 3) == shape['aspect_ratio'])
        if kind == 'pinyin':
            return len(spec['syllables']) == shape['syllable_count'] and spec['blank_count'] == shape['blank_count']
        if kind == 'dialogue':
            return shape['speaker_count'] == 2
        nodes = spec['nodes']
        indexes = {node['id']: i for i, node in enumerate(nodes)}
        edges = {(indexes[edge['from']], indexes[edge['to']]) for edge in spec['edges']}
        return (len(nodes) == shape['node_count'] and sum(node['blank'] for node in nodes) == shape['blank_node_count']
                and edges == {tuple(edge) for edge in shape['edges']})
    except (OSError, ValueError, KeyError, TypeError):
        return False
