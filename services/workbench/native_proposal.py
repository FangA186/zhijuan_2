"""Normalize strict model arrays to internal image/semantic maps without guesses."""
from copy import deepcopy


def strict_proposal(value):
    value = deepcopy(value)
    for entry in value.get('bindings', []):
        if isinstance(entry.get('images'), dict):
            entry['images'] = [{'relationship_id': key, 'selector': selector}
                for key, selector in entry['images'].items()]
    if isinstance(value.get('asset_semantics', {}), dict):
        value['asset_semantics'] = [{'selector': key, **item}
            for key, item in value.get('asset_semantics', {}).items()]
    return value


def internal_proposal(value):
    value = deepcopy(value)
    for entry in value['bindings']:
        images = {}
        for image in entry['images']:
            if image['relationship_id'] in images: raise ValueError('NATIVE_IMAGE_BINDING_DUPLICATE')
            images[image['relationship_id']] = image['selector']
        entry['images'] = images
    semantics = {}
    for item in value.get('asset_semantics', []):
        if item['selector'] in semantics: raise ValueError('NATIVE_ASSET_SEMANTICS_DUPLICATE')
        semantics[item['selector']] = {key: val for key, val in item.items() if key != 'selector'}
    value['asset_semantics'] = semantics
    return value
