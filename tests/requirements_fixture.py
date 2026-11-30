"""Synthetic interpretation inputs; no teacher paper or model call."""
from services.requirements.catalogue import catalogue, digest
from tests.test_workbench_dynamic_structure_kind import structure


def fixture():
    tree = [{'id': f'u{i}', 'title': f'第{i}单元', 'child_nodes': [{'id': f'l{i}', 'title': f'课文{i}', 'child_nodes': []}]} for i in range(1, 5)]
    nodes = catalogue(tree)
    sources = [{'id': 'scope:0', 'origin': '教师', 'text': '第四单元除外', 'start': 0, 'source_hash': digest('第四单元除外')}]
    raw = structure(('fill_blank', 'short_answer'))
    proposal = {'summary': '第一至第三单元，排除第四单元', 'scope': {'base': 'whole_book', 'include_node_ids': [], 'exclude_node_ids': ['u4']},
                'requirements': [{'id': 'r1', 'kind': 'other', 'text': '第四单元除外', 'evidence': [{'source_id': 'scope:0', 'quote': '第四单元除外'}],
                                  'node_ids': [], 'question_ids': [], 'score_x100': None}],
                'source_coverage': [{'source_id': 'scope:0', 'status': 'interpreted', 'requirement_ids': ['r1']}], 'questions': [], 'adjustments': []}
    return nodes, sources, raw, proposal
