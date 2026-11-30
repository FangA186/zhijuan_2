"""Resolve explicit multi-textbook checkbox selections into source-bound scope JSON.

A partial parent's title provides context only. Allowed scope is the exact set of
selected leaves; duplicate labels across books never share identities.
"""
from .service import CurriculumService
from services.requirements.catalogue import catalogue, expand, digest


def resolve_selection(requested, *, repository=None):
    repo = repository or CurriculumService().repo
    if not isinstance(requested, list) or not requested:
        raise ValueError('请至少选择一本教材及其考查章节')
    seen, books, merged, subject = set(), [], {}, None
    for item in requested:
        if not isinstance(item, dict) or set(item) - {'material_id', 'node_ids', 'catalogue_hash'}:
            raise ValueError('教材选择字段无效')
        mid = item.get('material_id')
        if not isinstance(mid, str) or not mid or mid in seen:
            raise ValueError('教材不能重复或缺少编号')
        seen.add(mid)
        material = repo.get_material_by_id(mid)
        if not material or not material.is_visible:
            raise ValueError('所选教材不存在或当前不可用')
        if subject is not None and material.subject_name != subject:
            raise ValueError('当前融合出卷仅支持同学科教材；跨学科需单独配置')
        subject = material.subject_name
        tree = repo.get_chapter_tree(mid)
        if not isinstance(tree, list) or not tree:
            raise ValueError('所选教材没有可用目录')
        nodes = catalogue(tree)
        fingerprint = digest(nodes)
        if item.get('catalogue_hash') and item['catalogue_hash'] != fingerprint:
            raise ValueError('教材目录已变化，请重新勾选确认')
        selected = item.get('node_ids')
        if (not isinstance(selected, list) or not selected or any(not isinstance(x, str) for x in selected)
                or len(selected) != len(set(selected))):
            raise ValueError('每本教材至少勾选一个有效目录，且目录不能重复')
        try: allowed = expand(nodes, selected)
        except ValueError as exc: raise ValueError('勾选的目录不属于这本教材或已变化，请重新选择') from exc
        def key(node_id):
            # Length-prefixed material identity cannot collide with other books.
            return f'{len(mid)}:{mid}:{node_id}'
        def project(rows):
            result = []
            for row in rows:
                leaves = expand(nodes, [row['id']])
                if not leaves.intersection(allowed): continue
                children = project(row.get('child_nodes') or [])
                result.append({'node_id': row['id'], 'scoped_id': key(row['id']), 'title': row['title'],
                    'selection': 'all' if leaves <= allowed else 'partial', 'children': children})
            return result
        selected_tree = project(tree)
        retained = {node_id for node_id, node in nodes.items()
                    if node_id in allowed or any(child in allowed for child in expand(nodes, [node_id]))}
        for node_id, node in nodes.items():
            if node_id not in retained: continue
            merged[key(node_id)] = {**node, 'id': key(node_id), 'material_id': mid,
                'material_title': material.title, 'source_node_id': node_id,
                'parents': [key(x) for x in node['parents'] if x in retained],
                'children': [key(x) for x in node['children'] if x in retained]}
        books.append({'material_id': mid, 'title': material.title, 'dims': material.dims,
            'catalogue_hash': fingerprint, 'node_ids': [node_id for node_id in nodes if node_id in allowed],
            'selected_units': selected_tree})
    if sum(len(b['node_ids']) for b in books)>1000: raise ValueError('本次选择超过1000个目录叶节点，请缩小范围')
    return {'schema_version': 1, 'textbooks': books, 'catalogue': merged,
            'allowed_leaf_ids': [node['id'] for node in merged.values() if not node['children']],
            'selection_hash': digest(books)}
