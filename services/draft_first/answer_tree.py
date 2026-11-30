"""Ordered answer nodes across arbitrary legal containers, with export coverage."""
from .docx_helpers import node_bookmark
from .validation import validate_paper


def answer_nodes(content):
    validate_paper(content)
    children = {}
    for node in content['nodes']:
        children.setdefault(node['parent_id'], []).append(node)
    result = []

    def visit(parent):
        for node in sorted(children.get(parent, []), key=lambda n: (n['order'], n['node_id'])):
            nested = has_question(node['node_id'])
            direct_answer = any(child['kind'] in {'option', 'answer_space'}
                                for child in children.get(node['node_id'], []))
            if node['kind'] in {'question', 'subquestion'}:
                result.append((node, not nested or direct_answer))
            visit(node['node_id'])

    def has_question(parent):
        return any(child['kind'] in {'question', 'subquestion'} or has_question(child['node_id'])
                   for child in children.get(parent, []))

    visit(None)
    return result


def assert_answer_coverage(document, content):
    """Fail before READY if any declared question is absent or duplicated in output."""
    expected = [node_bookmark(n['node_id']) for n in content['nodes']
                if n['kind'] in {'question', 'subquestion'}]
    actual = document._element.xpath('//w:bookmarkStart/@w:name')
    if any(actual.count(name) != 1 for name in expected):
        raise ValueError('答题卡题目遗漏或重复，未生成可交付文件')
