"""Only resolve model-selected identities; never interpret natural-language scope."""
import hashlib
import json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def catalogue(tree):
    nodes = {}
    def visit(rows, parents):
        for row in rows:
            identity, title = row.get('id'), row.get('title')
            if not isinstance(identity, str) or not identity or identity in nodes or not isinstance(title, str):
                raise ValueError('教材目录编号缺失或重复，不能确认范围')
            children = row.get('child_nodes') or []
            nodes[identity] = {'id': identity, 'title': title, 'parents': list(parents),
                               'children': [item.get('id') for item in children]}
            visit(children, [*parents, identity])
    visit(tree, [])
    if not nodes:
        raise ValueError('教材目录为空，不能理解范围')
    return nodes


def expand(nodes, identities):
    result = set()
    def visit(identity):
        if identity not in nodes:
            raise ValueError('AI引用了当前教材以外的目录节点')
        node = nodes[identity]
        if node['children']:
            for child in node['children']: visit(child)
        else: result.add(identity)
    for identity in identities: visit(identity)
    return result


def resolve_scope(nodes, expression):
    included = expand(nodes, nodes if expression['base'] == 'whole_book' else expression['include_node_ids'])
    excluded = expand(nodes, expression['exclude_node_ids'])
    if expression['base'] == 'whole_book' and expression['include_node_ids']:
        raise ValueError('全册范围不能同时指定另一包含集合')
    # Overlap is valid subtraction (e.g. a unit except one lesson).
    # Whether this expression matches the teacher's intent belongs to AI review.
    selected = included - excluded
    if not selected:
        raise ValueError('AI理解的允许范围为空')
    # Stable original catalogue order, never set/hash iteration order.
    from .selected_curriculum import qualified_title
    return {'included_ids': [key for key in nodes if key in selected],
            'excluded_ids': [key for key in nodes if key in excluded],
            'topics': [qualified_title(nodes,key) for key in nodes if key in selected],
            'excluded_topics': [qualified_title(nodes,key) for key in nodes if key in excluded]}
