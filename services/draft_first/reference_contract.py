"""Answer-free reference identities and response formats for draft generation."""
from collections import Counter


def reference_contract(structure):
    result = []
    for section in (structure or {}).get('sections', []):
        questions = []
        def walk(items):
            for item in items:
                if item.get('children'):
                    walk(item['children'])
                else:
                    questions.append({'ref': 'reference-question:' + item['id'],
                        'number_label': item.get('number_label'), 'kind': item.get('kind'),
                        'response_format': item.get('response_format'),
                        'material_group_id': item.get('material_group_id')})
        walk(section.get('questions', []))
        result.append({'ref': 'reference-section:' + section['id'], 'title': section['title'],
                       'instructions': section.get('instructions'), 'questions': questions})
    return result


def validate_reference_contract(paper, contract):
    if not contract:
        return
    roots = [n for n in paper['nodes'] if n['parent_id'] is None]
    expected_sections = {s['ref'] for s in contract}
    section_refs = [r for n in roots for r in n.get('source_refs', []) if r.startswith('reference-section:')]
    if len(roots) != len(contract) or Counter(section_refs) != Counter(expected_sections):
        raise ValueError('大题结构必须逐项对应参考卷，每个根section引用唯一reference-section身份；不能拆分或遗漏大题')
    expected = {q['ref']: q for s in contract for q in s['questions']}
    owners = {}
    composite_parents = {node['parent_id'] for node in paper['nodes'] if node['kind'] == 'subquestion'}
    response_parents = {node['parent_id'] for node in paper['nodes']
                        if node['kind'] in {'option', 'answer_space'}}
    for node in paper['nodes']:
        refs = [r for r in node.get('source_refs', []) if r.startswith(('reference-question:', 'planned-question:'))]
        if node['kind'] in {'question', 'subquestion'}:
            if not refs and node['node_id'] in composite_parents - response_parents:
                continue
            if len(refs) != 1:
                raise ValueError('每个可作答题目须对应唯一reference-question身份：' + node['node_id'])
            if refs[0] in owners or refs[0] not in expected:
                raise ValueError('题目来源身份重复或未知：' + refs[0])
            owners[refs[0]] = node
    if set(owners) != set(expected):
        raise ValueError('参考题目覆盖不完整，缺少：' + ','.join(sorted(set(expected)-set(owners))))
    nodes = {n['node_id']: n for n in paper['nodes']}
    for section in contract:
        root = next(n for n in roots if section['ref'] in n.get('source_refs', []))
        for question in section['questions']:
            node = owners[question['ref']]
            ancestor = node
            while ancestor.get('parent_id'):
                ancestor = nodes[ancestor['parent_id']]
            if ancestor['node_id'] != root['node_id']:
                raise ValueError('题目被移到错误大题：' + question['ref'])
            if node.get('number_label') != question['number_label']:
                raise ValueError('参考题号不得静默改变：' + question['ref'])
            kind = question.get('kind') or ''
            options = [n for n in paper['nodes'] if n['parent_id']==node['node_id'] and n['kind']=='option']
            if (kind in {'single_choice','reading_choice','cloze_choice','listening_choice','multiple_choice'} or question.get('response_format') in {'standalone_choice','passage_choice'}) and len(options) < 2:
                raise ValueError('选择题缺少选项：' + question['ref'])
            if question.get('response_format') == 'chinese_hint':
                import re
                if not re.search(r'[（(][^（）()]*[\u3400-\u9fff][^（）()]*[）)]', node['text']):
                    raise ValueError('中文提示题缺少中文提示，不能改成首字母填空：' + question['ref'])
            if kind in {'grammar_fill','vocabulary_fill','writing'} and options:
                raise ValueError('非选择题被改为选择题：' + question['ref'])
    # One source passage must remain one shared passage, not independent stems.
    groups = {}
    for ref, source in expected.items():
        if source.get('material_group_id'):
            groups.setdefault(source['material_group_id'], []).append(owners[ref])
    for group, members in groups.items():
        parents = {n['parent_id'] for n in members}
        if len(parents) != 1 or nodes[next(iter(parents))]['kind'] != 'shared_material':
            raise ValueError('材料组必须保持共同shared_material父节点：' + group)
        bank = [q for q in expected.values() if q.get('material_group_id') == group
                and q.get('kind') == 'vocabulary_fill' and q.get('response_format') == 'word_bank_fill']
        if bank:
            from .text_tables import text_blocks
            material = nodes[next(iter(parents))]
            tables = [rows for kind, rows in text_blocks(material['text']) if kind == 'table']
            instructions = ' '.join(s.get('instructions') or '' for s in contract
                                    if any(q in s['questions'] for q in bank))
            required = len(bank) + (2 if '两项多余' in instructions else 0)
            if not tables or sum(bool(cell.strip()) for rows in tables for row in rows for cell in row) < required:
                raise ValueError('词库选词题缺少完整公开词库表，不能改成首字母填空：' + group)
            if '短语' in instructions:
                import re
                values = [cell.strip() for rows in tables for row in rows for cell in row
                          if re.search(r'[A-Za-z]{2}',cell) and cell.strip().casefold() not in
                          {'option','options','word','words','phrase','phrases','word bank','phrase bank'}]
                if (len(values) != required if '两项多余' in instructions else len(values) < required) or any(len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?",v)) < 2 for v in values):
                    raise ValueError('原卷要求短语词库，不能改为单词词库：' + group)
                if '每空一词' in instructions:
                    lengths = {len(re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?",v)) for v in values}
                    for source_question in bank:
                        stem = owners[source_question['ref']]['text']
                        if len(re.findall(r'[_＿]{3,}',stem)) not in lengths:
                            raise ValueError('短语题须按每空一词提供相应数量的独立空：' + source_question['ref'])



        insertion = [q for q in expected.values() if q.get('material_group_id') == group
                     and q.get('kind') == 'sentence_insertion']
        if insertion:
            import re
            text = nodes[next(iter(parents))]['text']
            labels = re.findall(r'(?m)^\s*([A-Z])[.．、)）]\s*', text)
            if len(set(labels)) < len(insertion) + 2:
                raise ValueError('七选五公共选项不完整：' + group)
