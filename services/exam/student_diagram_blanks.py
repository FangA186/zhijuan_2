"""Blank node positions are fixed source shape, never supplied answers."""
import json
from services import diagram_assets


def blank_indices(value,shape):
    if not isinstance(value,list) or len(value)!=shape.get('blank_node_count') or len(set(value))!=len(value):raise ValueError('NATIVE_DIAGRAM_BLANKS_INVALID')
    if any(type(i) is not int or not 0<=i<shape.get('node_count',0) for i in value):raise ValueError('NATIVE_DIAGRAM_BLANKS_INVALID')
    return sorted(value)


def asset_blank_positions_match(block,requirement):
    try:
        wanted=blank_indices(requirement['native_diagram_blank_indices'],requirement['diagram_shape'])
        metadata=json.loads((diagram_assets.ASSET_DIR/(block['asset_id']+'.json')).read_text())
        spec=metadata['spec']
        return spec['kind']=='mind_map' and [i for i,n in enumerate(spec['nodes']) if n['blank']]==wanted
    except (OSError,KeyError,TypeError,ValueError):return False
