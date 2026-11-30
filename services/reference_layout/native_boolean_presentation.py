"""Finite visible boolean options in an existing source-proven text container."""
from copy import deepcopy
import hashlib
import re

VERSION = 'native-boolean-inline.v1'
PROMPT = re.compile(r'([^/]+)/prompt/([0-9]+)\Z')
SEMANTIC_PROMPT = re.compile(r'([^/]+)/prompt/([0-9]+)(?:/(?:header/[0-9]+|cell/[0-9]+/[0-9]+))?\Z')


def compose_boolean_options(questions, atoms, selector_aliases, semantic_components=None):
    """Copy atoms only; exact public candidates and option text remain unchanged."""
    if semantic_components is not None and set(semantic_components) != set(selector_aliases):
        raise ValueError('NATIVE_BOOLEAN_SEMANTIC_COMPONENT_COVERAGE_INVALID')
    result, records = deepcopy(atoms), []
    def visit(node):
        owner = node['local_id']
        if node['kind'] == 'true_false':
            prefix = owner + '/option/'
            existing = {target for target in selector_aliases.values() if target.startswith(prefix)}
            if not existing:
                options = node['options']
                if len(options) != 2 or any(len(option['content']) != 1 or
                        option['content'][0]['type'] != 'text' for option in options):
                    raise ValueError('NATIVE_BOOLEAN_INLINE_OPTIONS_UNSUPPORTED')
                option_keys = [f"{owner}/option/{option['id']}/0" for option in options]
                if set(option_keys) != {key for key in result if key.startswith(prefix)}:
                    raise ValueError('NATIVE_BOOLEAN_INLINE_OPTION_COVERAGE_INVALID')
                pattern = SEMANTIC_PROMPT if semantic_components is not None else PROMPT
                candidates = [(source, target, pattern.fullmatch(target))
                    for source, target in selector_aliases.items() if pattern.fullmatch(source)]
                candidates = [(source, target, match) for source, target, match in candidates
                    if match and match[1] == owner and result.get(target, (None,))[0] == 'text']
                if semantic_components is not None:
                    candidates = [entry for entry in candidates if eligible_leaf(entry[0], semantic_components)]
                    if len(candidates) != 1:
                        raise ValueError('NATIVE_BOOLEAN_INLINE_CONTAINER_AMBIGUOUS')
                    source, target, _ = candidates[0]
                else:
                    if not candidates or len({source.split('/', 1)[0] for source, _, _ in candidates}) != 1:
                        raise ValueError('NATIVE_BOOLEAN_INLINE_CONTAINER_AMBIGUOUS')
                    source, target, _ = max(candidates, key=lambda value: int(value[2][2]))
                if any(result.get(key, (None,))[0] != 'text' for key in option_keys):
                    raise ValueError('NATIVE_BOOLEAN_INLINE_TEXT_REQUIRED')
                texts = [result[key][1] for key in option_keys]
                composed = result[target][1] + '（A.' + texts[0] + ' / B.' + texts[1] + '）'
                result[target] = ('text', composed)
                for key in option_keys:
                    del result[key]
                records.append({'version': VERSION, 'source_selector': source,
                    'target_selector': target, 'consumed_option_atoms': option_keys,
                    'composed_text_sha256': hashlib.sha256(composed.encode()).hexdigest(),
                    'option_text_lengths': [len(text) for text in texts]})
        for child in node['children']:
            visit(child)
    for question in questions:
        visit(question)
    return result, {'version': VERSION, 'compositions': records}


def eligible_leaf(selector, components):
    item = components.get(selector, {})
    owner = selector.split('/', 1)[0]
    numbering = item.get('numbering_role') or {}
    return (item.get('role') in {'question_stem', 'table_cell'}
            and item.get('label_owner_id') == owner
            and numbering.get('label_owner_id') == owner
            and numbering.get('role') in {'main', 'subquestion'})
