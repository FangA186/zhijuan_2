"""OOXML four-dimensional integrity checks and human-readable node labels."""
from .docx_helpers import node_bookmark

W_NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
W_P = '{%s}p' % W_NS['w']
W_NAME = '{%s}name' % W_NS['w']
KIND_NAMES = {
    'section': '大题', 'shared_material': '共享材料', 'question': '题目',
    'subquestion': '小题', 'option': '选项', 'answer_space': '作答区',
    'image': '配图', 'paragraph': '段落',
}
NAMED_KINDS = {'section': '大题', 'question': '题', 'subquestion': '小题', 'option': '选项'}


def _short(text):
    collapsed = ' '.join((text or '').split())
    return (collapsed[:12] + '…') if len(collapsed) > 12 else collapsed


def _local_label(node):
    kind, num = node.get('kind') or '', (node.get('number_label') or '').strip()
    if kind in NAMED_KINDS and num:
        return f'选项{num}' if kind == 'option' else f'第{num}{NAMED_KINDS[kind]}'
    if kind in {'section', 'question', 'shared_material'}:
        snippet = _short(node.get('text'))
        base = KIND_NAMES[kind]
        return f'{base}「{snippet}」' if snippet else base
    return KIND_NAMES.get(kind, kind or '节点')


def node_label(node, by_id):
    """Readable hierarchical locator for error messages, ending with node_id."""
    if not node:
        return '未知节点'
    parts, cur, seen = [], by_id.get(node.get('parent_id')), {node['node_id']}
    while cur is not None and cur['node_id'] not in seen and len(parts) < 2:
        seen.add(cur['node_id'])
        if cur.get('kind') != 'section' or node.get('kind') in {'shared_material', 'answer_space', 'image', 'paragraph'}:
            parts.append(_local_label(cur))
        cur = by_id.get(cur.get('parent_id'))
    prefix = ''.join(reversed(parts))
    local = _local_label(node)
    joined = f'{prefix}的{local}' if prefix and node.get('kind') not in {'question', 'subquestion'} else f'{prefix}{local}'
    return f"{joined}({node['node_id']})"


def _tree_children(nodes):
    by_id = {n['node_id']: n for n in nodes}
    groups = {None: []}
    for node in nodes:
        pid = node.get('parent_id')
        groups.setdefault(pid if pid in by_id else None, []).append(node)
    for group in groups.values():
        group.sort(key=lambda n: (n.get('order', 0), n['node_id']))
    return by_id, groups


def preorder_node_ids(content):
    """Deterministic pre-order node ids covering the entire tree."""
    nodes = content.get('nodes') or []
    _, groups = _tree_children(nodes)
    ordered, seen = [], set()

    def walk(pid):
        for child in groups.get(pid, ()):
            nid = child['node_id']
            if nid not in seen:
                seen.add(nid)
                ordered.append(nid)
                walk(nid)

    walk(None)
    for node in nodes:
        if node['node_id'] not in seen:
            seen.add(node['node_id'])
            ordered.append(node['node_id'])
            walk(node['node_id'])
    return ordered


def _para_of(element):
    cur = element
    while cur is not None and cur.tag != W_P:
        cur = cur.getparent()
    return cur


def _collect_positions(root, content, by_id):
    by_mark = {node_bookmark(nid): nid for nid in by_id}
    unknown, duplicates, pos, para = [], [], {}, {}
    for index, start in enumerate(root.xpath('.//w:bookmarkStart', namespaces=W_NS)):
        mark = start.get(W_NAME)
        nid = by_mark.get(mark)
        if nid is None:
            unknown.append(mark or '')
        elif nid in pos:
            duplicates.append(nid)
        else:
            pos[nid], para[nid] = index, _para_of(start)
    if unknown:
        raise ValueError('Word公开节点书签不完整或重复（未知书签）：' + ','.join(unknown[:6]))
    if duplicates:
        raise ValueError('Word公开节点书签不完整或重复（重复书签）：' + '、'.join(node_label(by_id[nid], by_id) for nid in duplicates[:6]))
    missing = [nid for nid in preorder_node_ids(content) if nid not in pos]
    if missing:
        raise ValueError(f'Word公开节点书签不完整或重复（缺少{len(missing)}个）：' + '、'.join(node_label(by_id[nid], by_id) for nid in missing[:6]))
    return pos, para


def _assert_increasing(ids, pos, by_id):
    for left, right in zip(ids, ids[1:]):
        if pos[left] >= pos[right]:
            raise ValueError(f'Word节点阅读顺序倒序：{node_label(by_id[right], by_id)} 出现在 {node_label(by_id[left], by_id)} 之前')


def _assert_boundaries(inline_kids, groups, bound, pos, para, by_id, *, same_para=None):
    def descendants(nid):
        for child in groups.get(nid, ()):
            cid = child['node_id']
            if cid not in bound:
                yield cid
            yield from descendants(cid)

    for left, right in zip(inline_kids, inline_kids[1:]):
        rpos = pos[right['node_id']]
        for desc in descendants(left['node_id']):
            if same_para is not None and para.get(desc) is not same_para:
                continue
            if pos[desc] >= rpos:
                raise ValueError(f'Word节点归属越界：{node_label(by_id[desc], by_id)} 错位落入 {node_label(right, by_id)} 之后')


def assert_ooxml_tree_integrity(root, content, grid_bound=None):
    """Validate bookmark completeness, uniqueness, parent containment and reading order."""
    nodes = content.get('nodes') or []
    by_id, groups = _tree_children(nodes)
    bound = set(grid_bound.keys() if isinstance(grid_bound, dict) else (grid_bound or ()))
    pos, para = _collect_positions(root, content, by_id)
    for nid, node in by_id.items():
        pid = node.get('parent_id')
        if pid in pos and pos[nid] <= pos[pid]:
            raise ValueError(f'Word节点父子归属错位：{node_label(node, by_id)} 出现在父节点 {node_label(by_id[pid], by_id)} 之前')
    for pid, kids in groups.items():
        parent = by_id.get(pid)
        inline = [c for c in kids if c['node_id'] not in bound]
        parent_p = para.get(pid) if parent else None
        is_shared_p = (parent is not None and parent.get('kind') == 'shared_material' and inline
                       and parent_p is not None and all(c.get('kind') == 'question' and para.get(c['node_id']) is parent_p for c in inline))
        if is_shared_p:
            _assert_increasing([c['node_id'] for c in inline], pos, by_id)
            _assert_boundaries(inline, groups, bound, pos, para, by_id, same_para=parent_p)
            for q in inline:
                q_kids = [c for c in groups.get(q['node_id'], ()) if c['node_id'] not in bound]
                _assert_increasing([c['node_id'] for c in q_kids if c.get('kind') == 'option'], pos, by_id)
                _assert_increasing([c['node_id'] for c in q_kids if c.get('kind') != 'option'], pos, by_id)
            continue
        is_cloze_q = (parent is not None and parent.get('kind') == 'question'
                      and (by_id.get(parent.get('parent_id')) or {}).get('kind') == 'shared_material'
                      and parent_p is not None and any(c.get('kind') == 'answer_space' and para.get(c['node_id']) is parent_p for c in inline))
        if is_cloze_q:
            _assert_increasing([c['node_id'] for c in inline if c.get('kind') == 'option'], pos, by_id)
            _assert_increasing([c['node_id'] for c in inline if c.get('kind') == 'answer_space'], pos, by_id)
            continue
        _assert_increasing([c['node_id'] for c in inline], pos, by_id)
        _assert_boundaries(inline, groups, bound, pos, para, by_id)
