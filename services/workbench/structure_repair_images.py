"""Validate only source-proven stem/image deltas, preserving original semantics."""
from copy import deepcopy


def preflight_bindings(bindings, scope):
    result = deepcopy(bindings)
    for entry in result:
        fact = scope.get(entry['paragraph_id'])
        if not fact: continue
        entry['action'] = 'replace'
        entry['answer_space_for'] = None
        entry['selectors'] = [None] * len(fact['text_part_nonempty'])
        entry['images'] = {rid: f"{fact['owner']}/prompt/{900 + i}"
            for i, rid in enumerate(fact['relationship_ids'])}
    return result


def validate_image_delta(before, after, scope):
    """Reset validated candidate deltas in copies for the ordinary frozen comparison."""
    old_entries = before['bindings']
    new_entries = after['bindings']
    if len(old_entries) != len(new_entries): raise ValueError('不得增删绑定段落')
    added, expected_kind = set(), {}
    for index, (old, new) in enumerate(zip(old_entries, new_entries)):
        fact = scope.get(old['paragraph_id'])
        if not fact: continue
        if (new.get('action') != 'replace' or new.get('paragraph_id') != old['paragraph_id']
                or new.get('answer_space_for') is not None
                or len(new.get('selectors', [])) != len(fact['text_part_nonempty'])):
            raise ValueError('混合题干修复必须保留原段和文本部件，清除错误空白分类')
        expected = set(fact['relationship_ids'])
        images = new.get('images', [])
        if len(images) != len(expected) or {item['relationship_id'] for item in images} != expected:
            raise ValueError('混合题干图关系必须精确覆盖')
        for needed, selector in zip(fact['text_part_nonempty'], new['selectors']):
            if needed and not selector: raise ValueError('非空题干容器必须有新公开文本绑定')
            if selector and selector.partition('/')[0] != fact['owner']:
                raise ValueError('混合题干文本不可跨题归属')
        for image in images:
            selector = image['selector']
            if selector.partition('/')[0] != fact['owner'] or selector in added:
                raise ValueError('新增图语义归属错误或重复')
            added.add(selector); expected_kind[selector] = fact['diagram_kind']
        new_entries[index] = deepcopy(old)
    original = {item['selector']: item for item in before.get('asset_semantics', [])}
    updated = {item['selector']: item for item in after.get('asset_semantics', [])}
    if any(updated.get(key) != val for key, val in original.items()) or set(updated) - set(original) != added:
        raise ValueError('仅允许为新增受限图绑定新增语义，原语义冻结')
    if added & set(original): raise ValueError('不得覆盖既有图语义')
    for selector in added:
        item = updated[selector]
        shape = item['diagram_shape']
        if item['diagram_kind'] != expected_kind[selector]: raise ValueError('新增图语义必须符合冻结原题型')
        if (item['diagram_kind'] == 'pinyin' and shape.get('blank_count', 0) < 1
                or item['diagram_kind'] == 'mind_map' and shape.get('blank_node_count', 0) < 1):
            raise ValueError('新增拼音或思维导图必须保留非零空白项')
    after['asset_semantics'] = deepcopy(before.get('asset_semantics', []))
