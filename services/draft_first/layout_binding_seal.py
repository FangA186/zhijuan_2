"""Seal reviewed format edits into the immutable compiled binding."""
from copy import deepcopy
from hashlib import sha256
import json
from .canonical_student_word import is_canonical
from .layout_edit_contract import allowed_edits, assert_edits, merge_edits


def _hash(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def seal_binding(compiled, edits, content, proposal):
    """Return a new binding whose hash covers cumulative whitelisted edits."""
    if is_canonical(compiled):
        if edits or any(compiled.get(key) for key in ('visual_edits', 'node_format', 'header_format')):
            raise ValueError('原卷视觉复核只可报告问题')
        return compiled
    validated = assert_edits({'edits': merge_edits(compiled.get('visual_edits'), edits)},
                             allowed_edits(content, proposal))
    node_format, header_format = {}, {}
    for row in validated:
        target = node_format if row['target'] == 'node' else header_format
        target[row['id']] = deepcopy(row['format'])
    sealed = deepcopy(compiled)
    sealed['visual_edits'] = validated
    sealed['node_format'] = node_format
    sealed['header_format'] = header_format
    base = {key: value for key, value in sealed.items() if key != 'binding_hash'}
    sealed['binding_hash'] = _hash(base)
    return sealed


def overlay_content(content, binding):
    """Apply node formatting at render time without changing the frozen content."""
    document = deepcopy(content)
    if is_canonical(binding):
        return document
    overrides = binding.get('node_format') or {}
    for node in document.get('nodes', []):
        values = overrides.get(node.get('node_id'))
        if values:
            node['format'] = {**(node.get('format') or {}), **deepcopy(values)}
    return document
