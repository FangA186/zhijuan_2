"""Historical response checks kept for explicit legacy callers only."""
import re

BLANK = re.compile(r'[_＿─—]{3,}|□{3,}')


def validate_authored_answer_spaces(paper, *, allow_empty_default=False):
    if paper.get('status') == 'PARTIAL':
        return
    missing = [node['node_id'] for node in paper['nodes']
               if node['kind'] == 'answer_space' and not BLANK.search(node['text'])
               and not (allow_empty_default and not node['text'].strip())]
    if missing:
        raise ValueError('作答空间只有名称，没有实际书写行：' + ', '.join(missing)
            + '。保留题面，在这些answer_space.text中写出实际下划线；多行用换行分隔。'
              '作文根据字数提供足够行数，400字作文至少20行。不能只写“作答区”或“作文格”。')
    by_id = {node['node_id']: node for node in paper['nodes']}
    for node in paper['nodes']:
        if node['kind'] != 'answer_space':
            continue
        parent = by_id.get(node.get('parent_id'), {})
        description = node['text'] + parent.get('text', '') + ''.join(
            child['text'] for child in paper['nodes']
            if child.get('parent_id') == node.get('parent_id') and child['kind'] == 'paragraph')
        words = re.search(r'(?:不少于|至少)\s*(\d+)\s*字', description)
        if words and re.search(r'作文|习作|写作|作文格', description):
            minimum = (int(words.group(1)) + 19) // 20
            lines = sum(bool(re.fullmatch(r'\s*[_＿─—]{3,}\s*', line)) for line in node['text'].splitlines())
            if lines < minimum:
                raise ValueError(f"{node['node_id']} 作文书写行不足：需要至少{minimum}行，当前{lines}行；保留题面并补足独立横线。")


def validate_on_paper_answers(paper, spec):
    from .paper_delivery import delivery_mode, PAPER_ONLY
    mode = delivery_mode(spec)
    if mode not in {'combined', PAPER_ONLY}:
        return
    from .answer_tree import answer_nodes
    validate_authored_answer_spaces(paper)
    nodes = {node['node_id']: node for node in paper['nodes']}
    children = {}
    for node in nodes.values():
        children.setdefault(node['parent_id'], []).append(node)
    missing = []
    for node, needs in answer_nodes(paper):
        if not needs or BLANK.search(node['text']):
            continue
        response = children.get(node['node_id'], [])
        if mode == 'combined':
            has_space = any(child['kind'] in {'answer_space', 'option'} for child in response)
        else:
            has_space = any(child['kind'] == 'option' or
                            (child['kind'] in {'answer_space', 'paragraph'} and BLANK.search(child['text']))
                            for child in response) or _shared_blank(node, nodes)
        if not has_space:
            missing.append(node['node_id'])
    if missing:
        label = '题卡合一' if mode == 'combined' else '无需答题卡的试卷'
        raise ValueError(label + '缺少可作答位置：' + ', '.join(missing) + '；请为这些题增加完整answer_space，不得删除题目。')


def _shared_blank(node, nodes):
    parent = nodes.get(node['parent_id'], {})
    label = re.sub(r'[\s()（）.．、]', '', node.get('number_label') or '')
    if parent.get('kind') != 'shared_material' or not label:
        return False
    numbered_blank = (r'(?<!\d)(?:第\s*|[(（]\s*)?' + re.escape(label)
                      + r'(?!\d)[\s题)）.．、:：]*(?:' + BLANK.pattern + ')')
    return bool(re.search(numbered_blank, parent['text']))
