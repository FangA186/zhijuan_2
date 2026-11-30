"""JSON Schema fragments shared by the six existing public/native contracts."""
from .scientific_diagrams import FAMILIES


def obj(properties):
    return {'type': 'object', 'additionalProperties': False, 'required': list(properties), 'properties': properties}


def shape_schema():
    return obj({'family': {'enum': list(FAMILIES)}, 'panel_count': {'type': 'integer', 'minimum': 1, 'maximum': 8},
                'aspect_ratio': {'type': 'number', 'minimum': .05, 'maximum': 20}})


def spec_schema():
    coordinate = {'type': 'number', 'minimum': 8, 'maximum': 2552}
    point = {'type': 'array', 'items': coordinate, 'minItems': 2, 'maxItems': 2}
    variants = []
    for kind in ('line', 'polyline', 'arrow', 'rect', 'ellipse', 'text'):
        fields = {'type': {'const': kind}, 'panel': {'type': 'integer', 'minimum': 0, 'maximum': 7}}
        if kind in ('line', 'polyline', 'arrow'):
            fields['points'] = {'type': 'array', 'items': point, 'minItems': 2,
                                'maxItems': 40 if kind == 'polyline' else 2}
        elif kind in ('rect', 'ellipse'):
            fields['box'] = {'type': 'array', 'items': coordinate, 'minItems': 4, 'maxItems': 4}
        else:
            fields.update(x=coordinate, y=coordinate, text={'type': 'string', 'minLength': 1, 'maxLength': 64},
                          size={'type': 'integer', 'minimum': 12, 'maximum': 40})
        variants.append(obj(fields))
    return obj({'kind': {'const': 'scientific'}, 'family': {'enum': list(FAMILIES)},
                'width': {'type': 'integer', 'minimum': 128, 'maximum': 2560},
                'height': {'type': 'integer', 'minimum': 128, 'maximum': 2560},
                'panel_count': {'type': 'integer', 'minimum': 1, 'maximum': 8},
                'elements': {'type': 'array', 'minItems': 1, 'maxItems': 160, 'items': {'oneOf': variants}}})
