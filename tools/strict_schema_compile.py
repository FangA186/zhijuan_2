"""Provider schema compilation with explicit failures for unsupported constraints."""
from copy import deepcopy
from itertools import combinations
try:
    from tools.strict_schema_conditions import expand_conditions
except ModuleNotFoundError:
    from strict_schema_conditions import expand_conditions

KEYWORDS = {'type', 'properties', 'items', 'enum', 'anyOf', '$ref', '$defs', 'description',
            'minimum', 'maximum', 'exclusiveMinimum', 'exclusiveMaximum', 'multipleOf',
            'pattern', 'format', 'minLength', 'maxLength', 'minItems', 'maxItems', 'uniqueItems',
            'required', 'additionalProperties'}
ANNOTATIONS = {'$schema', '$id', 'title', 'default', 'examples', '$comment'}


def resolved(node, root):
    if '$ref' not in node:
        return node
    ref = node['$ref']
    if not ref.startswith('#/'):
        raise ValueError('SCHEMA_EXTERNAL_REF_UNSUPPORTED')
    result = root
    for key in ref[2:].split('/'):
        result = result[key.replace('~1', '/').replace('~0', '~')]
    return result


def disjoint(left, right, root):
    left, right = resolved(left, root), resolved(right, root)
    def types(node):
        value = node.get('type')
        return set(value if isinstance(value, list) else [value])
    if None not in types(left) | types(right) and not types(left) & types(right):
        return not {'number', 'integer'} <= types(left) | types(right)
    if types(left) != {'object'} or types(right) != {'object'}:
        return False
    lp, rp = left.get('properties', {}), right.get('properties', {})
    for key in set(left.get('required', [])) & set(right.get('required', [])):
        a, b = lp.get(key, {}), rp.get(key, {})
        av = a.get('enum', [a['const']] if 'const' in a else None)
        bv = b.get('enum', [b['const']] if 'const' in b else None)
        if av is not None and bv is not None and not set(av) & set(bv):
            return True
    return (left.get('additionalProperties') is False and bool(set(right.get('required', [])) - set(lp))
            or right.get('additionalProperties') is False and bool(set(left.get('required', [])) - set(rp)))


def compile_schema(node, root=None):
    if not isinstance(node, dict):
        return deepcopy(node)
    root = node if root is None else root
    node = expand_conditions(node, root)
    result = {}
    for key, value in node.items():
        if key in ANNOTATIONS:
            continue
        if key == 'oneOf':
            if not all(disjoint(a, b, root) for a, b in combinations(value, 2)):
                raise ValueError('SCHEMA_ONEOF_OVERLAP_UNSUPPORTED')
            result['anyOf'] = [compile_schema(child, root) for child in value]
        elif key == 'const':
            result['enum'] = [value]
        elif key not in KEYWORDS:
            raise ValueError(f'SCHEMA_KEYWORD_UNSUPPORTED:{key}')
        elif key in {'properties', '$defs'}:
            result[key] = {name: compile_schema(child, root) for name, child in value.items()}
        elif key == 'anyOf':
            result[key] = [compile_schema(child, root) for child in value]
        else:
            result[key] = compile_schema(value, root) if isinstance(value, dict) else deepcopy(value)
    if 'enum' in result and not any(key in result for key in ('type', 'anyOf', '$ref')):
        types = {type(value) for value in result['enum']}
        supported = {str: 'string', int: 'integer', float: 'number', bool: 'boolean'}
        if len(types) != 1 or next(iter(types)) not in supported:
            raise ValueError('Untyped mixed or null enum requires an explicit supported schema')
        result['type'] = supported[next(iter(types))]
    if result.get('type') == 'object':
        # Strict providers require every property. Nullable optional values stay
        # nullable; never invent a null type that the canonical schema rejects.
        result['required'] = list(result.get('properties', {}))
        result['additionalProperties'] = False
    return result
