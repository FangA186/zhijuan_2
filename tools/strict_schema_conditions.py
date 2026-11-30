"""Lossless expansion of finite discriminator conditionals, never silent removal."""
from copy import deepcopy


def intersect(left, right):
    if left == right:
        return deepcopy(left)
    if 'oneOf' in left and right in left['oneOf']:
        return deepcopy(right)
    result = deepcopy(left)
    for key, value in right.items():
        if key not in result:
            result[key] = deepcopy(value)
        elif key == 'properties':
            for name, child in value.items():
                result[key][name] = intersect(result[key].get(name, {}), child)
        elif key == 'required':
            result[key] = list(dict.fromkeys(result[key] + value))
        elif key in {'minimum', 'minItems', 'minLength'}:
            result[key] = max(result[key], value)
        elif key in {'maximum', 'maxItems', 'maxLength'}:
            result[key] = min(result[key], value)
        elif result[key] != value:
            raise ValueError(f'SCHEMA_INTERSECTION_UNSUPPORTED:{key}')
    if 'const' in result and 'enum' in result:
        if result['const'] not in result['enum']:
            raise ValueError('SCHEMA_EMPTY_INTERSECTION')
        result.pop('enum')
    return result


def expand_conditions(node, root):
    clauses = node.get('allOf')
    if clauses is None:
        return node
    fields = set()
    for clause in clauses:
        condition = clause.get('if', {})
        properties = condition.get('properties', {})
        if (set(condition) - {'properties', 'required'} or len(properties) != 1
                or set(condition.get('required', [])) - set(properties)):
            raise ValueError('SCHEMA_CONDITION_UNSUPPORTED')
        if set(clause) - {'if', 'then', 'else'}:
            raise ValueError('SCHEMA_CONDITION_UNSUPPORTED')
        fields.update(properties)
    if len(fields) != 1:
        raise ValueError('SCHEMA_DISCRIMINATOR_UNSUPPORTED')
    field = next(iter(fields))
    discriminator = node.get('properties', {}).get(field, {})
    if '$ref' in discriminator:
        ref = discriminator['$ref']
        if not ref.startswith('#/'):
            raise ValueError('SCHEMA_EXTERNAL_REF_UNSUPPORTED')
        discriminator = root
        for key in ref[2:].split('/'):
            discriminator = discriminator[key.replace('~1', '/').replace('~0', '~')]
    values = discriminator.get('enum')
    if not values:
        raise ValueError('SCHEMA_DISCRIMINATOR_REQUIRED')
    branches = []
    for value in values:
        branch = deepcopy(node)
        branch.pop('allOf')
        branch['properties'][field] = {'const': value}
        for clause in clauses:
            test = clause['if']['properties'][field]
            if set(test) not in ({'const'}, {'enum'}):
                raise ValueError('SCHEMA_CONDITION_UNSUPPORTED')
            matches = value == test['const'] if 'const' in test else value in test['enum']
            branch = intersect(branch, clause.get('then' if matches else 'else', {}))
        branches.append(branch)
    return {'anyOf': branches}
