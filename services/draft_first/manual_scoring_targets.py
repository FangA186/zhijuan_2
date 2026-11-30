"""Build immutable scoring limits and chapter membership from saved server data."""
import re
from unicodedata import normalize

from .validation import node_map

_SCORE_TEXT = r'([0-9]+)(?:\.([0-9]{1,2}))?\s*分'
_CHAPTER_SCORE = re.compile(
    rf'\(\s*(?:(?:本大题)?共|满分)?\s*{_SCORE_TEXT}\s*\)$'
    rf'|(?:^|[,;:、\s])(?:(?:本大题)?共|满分)\s*{_SCORE_TEXT}$'
)


def _first_score(*values, minimum=0):
    for value in values:
        if type(value) is int or (type(value) is float and value.is_integer()):
            if value >= minimum:
                return int(value)
    return None


def _ancestors(nodes, node_id):
    while node_id is not None:
        yield nodes[node_id]
        node_id = nodes[node_id]['parent_id']


def _chapter_ids(item, paths):
    return {paths[owner][-1]['node_id'] for owner in item['owner_node_ids']}


def _displayed_chapter_score(chapter):
    heading = (chapter['text'].splitlines() or [''])[0]
    match = _CHAPTER_SCORE.search(normalize('NFKC', heading).strip())
    if match is None:
        return None
    whole, fraction = match.group(1, 2) if match[1] is not None else match.group(3, 4)
    return int(whole) * 100 + int((fraction or '').ljust(2, '0'))


def _coverage_issue(nodes, paths, leaves):
    covered = set()
    for item in leaves:
        for owner in item['owner_node_ids']:
            path = paths[owner] if item['kind'] == 'question' else paths[owner][:1]
            question = next((node for node in path if node['kind'] in {'question', 'subquestion'}), None)
            if question is not None:
                covered.add(question['node_id'])
    sub_parents = {node['parent_id'] for node in nodes.values() if node['kind'] == 'subquestion'}
    response_parents = {node['parent_id'] for node in nodes.values()
                        if node['kind'] in {'option', 'answer_space'}}
    missing = [node for node in nodes.values() if node['kind'] in {'question', 'subquestion'}
               and node['node_id'] not in sub_parents - response_parents
               and not ({a['node_id'] for a in paths[node['node_id']]} & covered)]
    if missing:
        return '有题目缺少评分项，请核对评分方案'
    return None


def _memberships(plan, chapters, paths):
    members = {node['node_id']: [] for node in chapters}
    subtotal_members = {item['item_id']: [] for item in plan['items'] if item['kind'] == 'subtotal'}
    chapter_subtotals = {}
    issues = []
    leaves = []
    index = {item['item_id']: item for item in plan['items']}
    for item in plan['items']:
        if item['kind'] == 'subtotal':
            scope = set(item['owner_node_ids']) & members.keys()
            if scope and (len(scope) != 1 or len(_chapter_ids(item, paths)) != 1):
                issues.append('大题小计跨多个大题，请核对评分方案')
            elif scope:
                chapter_subtotals[scope.pop()] = item
            continue
        leaves.append(item)
        if not item['contributes_to_maximum'] or item['kind'] == 'bonus':
            continue
        chapter_ids = _chapter_ids(item, paths)
        if len(chapter_ids) == 1:
            members[next(iter(chapter_ids))].append(item)
        else:
            issues.append('有评分项无法归入唯一大题，请核对评分方案')
        parent_id = item['included_in_item_id']
        while parent_id is not None:
            parent = index[parent_id]
            parent_chapters = _chapter_ids(parent, paths)
            if parent_chapters and chapter_ids != parent_chapters:
                issues.append('评分项的小计归属与题目所在大题不同')
            subtotal_members[parent_id].append(item['item_id'])
            parent_id = parent['included_in_item_id']
    return members, chapter_subtotals, subtotal_members, leaves, issues


def scoring_limits(document, plan, source):
    """Use scoring owners to count a shared value once, and never count a subtotal."""
    nodes = node_map(document)
    chapters = sorted((node for node in nodes.values() if node['parent_id'] is None),
                      key=lambda node: node['order'])
    paths = {node_id: tuple(_ancestors(nodes, node_id)) for node_id in nodes}
    members, chapter_subtotals, subtotal_members, leaves, issues = _memberships(plan, chapters, paths)
    if issue := _coverage_issue(nodes, paths, leaves):
        issues.append(issue)
    if not leaves:
        issues.append('评分方案缺少逐题分值')
    sections = []
    for chapter in chapters:
        node_id = chapter['node_id']
        subtotal = chapter_subtotals.get(node_id)
        assigned = members[node_id]
        declared = subtotal['points_x100'] if subtotal and subtotal['status'] == 'KNOWN' else None
        displayed = _displayed_chapter_score(chapter)
        if displayed is not None and declared is not None and displayed != declared:
            issues.append(f'第{len(sections) + 1}大题的卷面分值与评分方案小计不一致')
        target = _first_score(displayed, declared)
        if subtotal and target is None:
            issues.append(f'第{len(sections) + 1}大题的方案小计待定')
        sections.append({'node_id': node_id, 'target_x100': target,
                         'item_ids': [item['item_id'] for item in assigned],
                         'subtotal_item_id': subtotal['item_id'] if subtotal else None})
    fixed_subtotals = {item['item_id'] for item in chapter_subtotals.values()}
    derived = {item_id: children for item_id, children in subtotal_members.items()
               if item_id not in fixed_subtotals}
    for item in plan['items']:
        if item['item_id'] in derived and not derived[item['item_id']] and item['points_x100'] != 0:
            issues.append('有小计缺少可计分的子项，请核对评分方案')
    target = _first_score(source.get('target_total_score_x100'), plan['target_total_score_x100'], minimum=1)
    return {'target_total_score_x100': target, 'sections': sections, 'derived_subtotals': derived,
            'issues': list(dict.fromkeys(issues))}
