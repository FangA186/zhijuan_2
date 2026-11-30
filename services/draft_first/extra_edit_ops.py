"""Explicit formatting and positioning operations within the admitted edit scope."""
from copy import deepcopy
from .validation import DraftValidationError, node_map

EXTRA = {'set_format', 'set_document_format', 'set_title', 'move_node', 'insert_section'}


def apply_extra(document, operation, targets):
    if not isinstance(operation, dict) or operation.get('op') not in EXTRA:
        return False
    kind = operation['op']
    allowed = {
        'set_format': {'op', 'node_id', 'format'},
        'set_document_format': {'op', 'format'},
        'set_title': {'op', 'text'},
        'move_node': {'op', 'node_id', 'parent_id', 'order'},
        'insert_section': {'op', 'node'},
    }
    if set(operation) != allowed[kind]:
        raise DraftValidationError('排版操作字段不完整或包含未知字段')
    nodes = node_map(document)
    if kind in {'set_document_format', 'set_title', 'insert_section'}:
        if not set(nodes) <= targets:
            raise DraftValidationError('整卷格式或标题修改需要选择整卷')
    elif operation['node_id'] not in targets or operation['node_id'] not in nodes:
        raise DraftValidationError('排版操作超出已选择范围')
    if kind in {'set_format', 'set_document_format'}:
        owner = document if kind == 'set_document_format' else nodes[operation['node_id']]
        changes = operation['format']
        if not isinstance(changes, dict):
            raise DraftValidationError('格式修改必须是对象')
        updated = deepcopy(owner.get('format', {})) if changes else {}
        for key, value in changes.items():
            if value is not None:
                updated[key] = deepcopy(value)
        if updated:
            owner['format'] = updated
        else:
            owner.pop('format', None)
    elif kind == 'set_title':
        document['title'] = operation['text']
    elif kind == 'insert_section':
        node = deepcopy(operation['node'])
        if not isinstance(node, dict) or node.get('kind') != 'section' or node.get('parent_id') is not None:
            raise DraftValidationError('新增顶层内容需要一个大题栏目')
        if node.get('node_id') in nodes:
            raise DraftValidationError('新增栏目编号已存在')
        document['nodes'].append(node)
        targets.add(node['node_id'])
    else:
        parent = operation['parent_id']
        if parent is None and not set(nodes) <= targets:
            raise DraftValidationError('移动顶层栏目需要选择整卷')
        if parent is not None and (parent not in targets or parent not in nodes):
            raise DraftValidationError('目标位置超出已选择范围')
        order = operation['order']
        siblings = sorted((n for n in document['nodes'] if n['parent_id'] == parent
                           and n['node_id'] != operation['node_id']), key=lambda n:n['order'])
        if type(order) is not int or not 0 <= order <= len(siblings):
            raise DraftValidationError('目标排序位置无效')
        moving = nodes[operation['node_id']]
        siblings.insert(order, moving)
        moving['parent_id'] = parent
        for index, node in enumerate(siblings):
            node['order'] = index
    return True
