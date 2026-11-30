"""Answer-free image role shape, separate from source prose or target answers."""
import re
from services.reference_layout.native_selectors import flatten_selectors


def validate_asset_semantics(value, bindings, question_slots):
    expected = {selector for entry in bindings for selector in flatten_selectors(list(entry.get('images', {}).values()))
                if selector != 'context/student_fields' and not selector.startswith('context/public_margin/')}
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError('NATIVE_ASSET_SEMANTICS_REQUIRED')
    result = {}
    for selector, item in value.items():
        if selector.partition('/')[0] not in question_slots or not isinstance(item, dict):
            raise ValueError('NATIVE_ASSET_OWNER_INVALID')
        if set(item) != {'diagram_kind', 'diagram_shape'}:
            raise ValueError('NATIVE_ASSET_SEMANTICS_INVALID')
        kind, shape = item['diagram_kind'], item['diagram_shape']
        if not isinstance(shape, dict): raise ValueError('NATIVE_ASSET_SHAPE_INVALID')
        if kind == 'scientific':
            from services.scientific_diagrams import validate_shape
            validate_shape(shape)
            result[selector] = {'diagram_kind': kind, 'diagram_shape': shape}
            continue
        fields = {'pinyin': {'syllable_count', 'blank_count'}, 'dialogue': {'speaker_count'},
            'mind_map': {'node_count', 'blank_node_count', 'edges'}}
        if kind not in fields or set(shape) != fields[kind]:
            raise ValueError('NATIVE_ASSET_KIND_UNSUPPORTED')
        def count(key, low, high):
            if type(shape.get(key)) is not int or not low <= shape[key] <= high:
                raise ValueError('NATIVE_ASSET_SHAPE_INVALID')
        if kind == 'pinyin':
            count('syllable_count', 1, 8); count('blank_count', 1, 8)
            if shape['syllable_count'] != shape['blank_count']: raise ValueError('NATIVE_PINYIN_SHAPE_INVALID')
        elif kind == 'dialogue':
            count('speaker_count', 2, 2)
        else:
            count('node_count', 1, 10); count('blank_node_count', 0, shape['node_count'])
            edges = shape['edges']
            if not isinstance(edges, list) or len(edges) > 20: raise ValueError('NATIVE_ASSET_SHAPE_INVALID')
            for edge in edges:
                if (not isinstance(edge, list) or len(edge) != 2 or any(type(i) is not int or not 0 <= i < shape['node_count'] for i in edge)
                        or edge[0] == edge[1]): raise ValueError('NATIVE_ASSET_SHAPE_INVALID')
            if len({tuple(edge) for edge in edges}) != len(edges): raise ValueError('NATIVE_ASSET_SHAPE_INVALID')
        result[selector] = {'diagram_kind': kind, 'diagram_shape': shape}
    return result
