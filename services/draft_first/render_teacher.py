"""Teacher-only answers and rubric rendering from isolated model output."""
from .docx_helpers import as_bytes, assert_docx, new_document, question_nodes


def teacher_answers_docx(content, spec, scoring, answers):
    document = new_document(spec, content['title'] + '参考答案与评分标准', '教师专用／学生文件不得包含')
    from .answer_tree import answer_nodes
    ordered = answer_nodes(content)
    expected = {node['node_id'] for node, answerable in ordered if answerable}
    allowed = {node['node_id'] for node, _ in ordered}
    nodes = {node['node_id']: node for node in content['nodes']}
    independent = {owner for item in (scoring or {}).get('items', [])
                   if item['kind'] == 'independent' for owner in item['owner_node_ids']
                   if owner in nodes}
    allowed.update(independent)
    rows = answers.get('items') if isinstance(answers, dict) else None
    if not isinstance(rows, list):
        raise ValueError('教师答案结果无效')
    seen = set()
    for row in rows:
        node_id = row['node_id']
        if node_id not in allowed or node_id in seen:
            raise ValueError('教师答案绑定了未知或重复题目')
        if node_id in expected and not row.get('answer', '').strip():
            raise ValueError('可作答题缺少参考答案：' + node_id)
        if not row.get('rubric', '').strip():
            raise ValueError('教师答案缺少评分标准：' + node_id)
        seen.add(node_id)
        node = nodes[node_id]
        parent = nodes.get(node['parent_id'])
        label = ('第' + parent['number_label'] + '题' if node['kind'] == 'subquestion' and parent and parent.get('number_label') else '')
        label += (('第' + node['number_label'] + '题') if node['kind'] == 'question' else node.get('number_label') or '')
        if node_id in independent and node_id not in expected:
            label = '独立评分'
        document.add_heading(label or node_id, level=1)
        if row['answer']:
            document.add_paragraph('参考答案：' + row['answer']).paragraph_format.keep_with_next = True
        document.add_paragraph('评分标准：' + row['rubric'])
        if row.get('review_status') != 'PASS':
            document.add_paragraph('复核状态：' + row.get('review_status', 'REVIEW'))
    missing = expected - seen
    if missing:
        raise ValueError('教师答案未覆盖全部可作答题：' + '、'.join(sorted(missing)))
    document.add_heading('评分方案', level=1)
    for item in (scoring or {}).get('items', []):
        points = '未定' if item['points_x100'] is None else f"{item['points_x100'] / 100:g}分"
        owners = [nodes[identity] for identity in item['owner_node_ids'] if identity in nodes]
        title = '、'.join(_score_owner_label(nodes, n) for n in owners)
        kind = {'question':'题目分', 'subtotal':'小计，不重复计分', 'independent':'独立评分', 'bonus':'附加分'}.get(item['kind'], '评分项')
        document.add_paragraph(f"{title or '评分项目'}（{kind}）：{points}")
    data = as_bytes(document)
    assert_docx(data)
    return data


def _score_owner_label(nodes, node):
    label = node.get('number_label') or node['text']
    if node['kind'] == 'question' and node.get('number_label'):
        return '第' + label + '题'
    if node['kind'] == 'subquestion':
        parent = nodes.get(node['parent_id'])
        if parent:
            return _score_owner_label(nodes, parent) + label
    return label
