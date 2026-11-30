"""Build the diagnostic review contract and validate legacy format bindings.

The original Word workflow treats format overrides as teacher-owned. The old
allow-list remains for existing bindings and cannot change document content.
"""
from copy import deepcopy
import math

MAX_EDITS = 60
NODE_NUMBERS = {'font_size_pt': (8.0, 22.0), 'line_spacing': (1.0, 3.0),
                'space_before_pt': (0.0, 48.0), 'space_after_pt': (0.0, 48.0)}
NODE_ENUMS = {'option_layout': ('horizontal', 'vertical'),
              'question_number_style': ('plain', 'chinese', 'parenthesized')}
HEADER_NUMBERS = {'font_size_pt': (8.0, 22.0), 'space_before_pt': (0.0, 48.0),
                  'space_after_pt': (0.0, 48.0)}
HEADER_ENUMS = {'alignment': ('left', 'center', 'right', 'justify')}


def limits_json():
    return {'node_format': {key: list(value) for key, value in NODE_NUMBERS.items()},
            'node_enums': {key: list(value) for key, value in NODE_ENUMS.items()},
            'header_format': {key: list(value) for key, value in HEADER_NUMBERS.items()},
            'header_enums': {key: list(value) for key, value in HEADER_ENUMS.items()}}


def allowed_edits(content, proposal, *, review_only=False):
    """Expose current public targets for diagnosis or legacy binding checks."""
    nodes = [node['node_id'] for node in content.get('nodes', [])]
    headers = []
    for entry in (proposal or {}).get('source_blocks', []):
        if entry.get('role') != 'header':
            continue
        headers.extend(field['paragraph_id'] for field in entry.get('fields', []))
    if len(set(nodes)) != len(nodes) or len(set(headers)) != len(headers):
        raise ValueError('版式复核目标ID重复，停止执行')
    from .blank_space_contract import blank_space_rows
    context = [{'id': n['node_id'], 'kind': n['kind'], 'parent_id': n.get('parent_id'),
                'number_label': n.get('number_label'), 'text': n.get('text', ''),
                'protected_blank_rows': blank_space_rows(n)} for n in content.get('nodes', [])]
    header_context = [f for b in (proposal or {}).get('source_blocks', [])
                      if b.get('role') == 'header' for f in b.get('fields', [])]
    if review_only:
        return {'review_only': True, 'public_node_context': context, 'header_fields': header_context}
    return {'node_ids': sorted(nodes), 'header_ids': sorted(headers),
            'public_node_context': context, 'header_fields': header_context, **limits_json()}


def _check_number(value, low, high, label):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'{label}必须是{low:g}至{high:g}之间的数值')


def _normalize_format(target, values):
    if not isinstance(values, dict) or not values:
        raise ValueError('每项修改必须包含非空format对象')
    numbers = NODE_NUMBERS if target == 'node' else HEADER_NUMBERS
    enums = NODE_ENUMS if target == 'node' else HEADER_ENUMS
    unknown = set(values) - set(numbers) - set(enums)
    if unknown:
        raise ValueError('不允许的版式属性：' + ','.join(sorted(unknown))[:120])
    result = {}
    for key, value in values.items():
        if key in numbers:
            _check_number(value, *numbers[key], f'node格式{key}' if target == 'node' else f'header格式{key}')
            result[key] = float(value)
        else:
            if not isinstance(value, str) or value not in enums[key]:
                raise ValueError(f'不允许的{key}取值')
            result[key] = value
    return result


def assert_edits(payload, allowed):
    """Validate the tool file against trusted ids and fixed server ranges."""
    if not isinstance(payload, dict) or set(payload) != {'edits'}:
        raise ValueError('工具文件必须且只能包含edits数组')
    rows = payload['edits']
    if not isinstance(rows, list) or len(rows) > MAX_EDITS:
        raise ValueError(f'版式修改必须是数组且不超过{MAX_EDITS}项')
    if (allowed or {}).get('review_only') is True:
        if rows:
            raise ValueError('原卷视觉复核只可报告问题')
        return []
    node_ids = set((allowed or {}).get('node_ids') or [])
    header_ids = set((allowed or {}).get('header_ids') or [])
    if not node_ids or not header_ids:
        raise ValueError('服务端未提供可信版式修改目标')
    result, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'target', 'id', 'format'}:
            raise ValueError('每项修改必须且只能包含target/id/format')
        target, identifier = row.get('target'), row.get('id')
        if target not in {'node', 'header'}:
            raise ValueError('版式修改target只能是node或header')
        if not isinstance(identifier, str) or len(identifier) > 200:
            raise ValueError('版式修改目标ID无效')
        allowed_ids = node_ids if target == 'node' else header_ids
        if identifier not in allowed_ids:
            raise ValueError('版式修改目标不属于当前候选')
        key = (target, identifier)
        if key in seen:
            raise ValueError('同一版式目标不能重复修改')
        seen.add(key)
        result.append({'target': target, 'id': identifier,
                       'format': _normalize_format(target, row['format'])})
    return result


def merge_edits(existing, new, *, replace=True):
    """Merge cumulative rounds; a later round may override an earlier value."""
    rows = {(row['target'], row['id']): row for row in (existing or [])}
    for row in new or []:
        key = (row['target'], row['id'])
        if key in rows:
            previous = rows[key]['format']
            if not replace and any(name in previous and previous[name] != value
                                   for name, value in row['format'].items()):
                raise ValueError('多批复核对同一版式目标给出不同修改')
            row = {**row, 'format': {**previous, **row['format']}}
        rows[key] = deepcopy(row)
    return [rows[key] for key in sorted(rows, key=lambda item: (item[0], item[1]))]
