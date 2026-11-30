"""Deterministic PaperContent -> native public-question bridge."""
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from services.draft_first.native_bridge import draft_content_to_native

_SCHEMA = json.loads((Path(__file__).resolve().parents[1] / 'contracts/public-question.schema.json').read_text())


def content():
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 4, 'title': '卷',
            'status': 'EDITABLE_DRAFT', 'completeness_issues': [],
            'nodes': [
                {'node_id': 's1', 'kind': 'section', 'parent_id': None, 'order': 0,
                 'number_label': None, 'text': '一、积累', 'asset': None, 'source_refs': []},
                {'node_id': 'q1', 'kind': 'question', 'parent_id': 's1', 'order': 0,
                 'number_label': '1', 'text': '根据拼音写词语', 'asset': None, 'source_refs': []},
                {'node_id': 'q1a', 'kind': 'subquestion', 'parent_id': 'q1', 'order': 0,
                 'number_label': '（1）', 'text': '选择正确读音', 'asset': None, 'source_refs': []},
                {'node_id': 'o1', 'kind': 'option', 'parent_id': 'q1a', 'order': 0,
                 'number_label': None, 'text': 'A. 一', 'asset': None, 'source_refs': []},
                {'node_id': 'o2', 'kind': 'option', 'parent_id': 'q1a', 'order': 1,
                 'number_label': None, 'text': 'B. 二', 'asset': None, 'source_refs': []},
                {'node_id': 'q1b', 'kind': 'subquestion', 'parent_id': 'q1', 'order': 1,
                 'number_label': '（2）', 'text': '写出词语', 'asset': None, 'source_refs': []},
                {'node_id': 'a1', 'kind': 'answer_space', 'parent_id': 'q1b', 'order': 0,
                 'number_label': None, 'text': '', 'asset': None, 'source_refs': []},
                {'node_id': 'q2', 'kind': 'question', 'parent_id': 's1', 'order': 1,
                 'number_label': '2', 'text': '写出反义词', 'asset': None, 'source_refs': []},
                {'node_id': 'a2', 'kind': 'answer_space', 'parent_id': 'q2', 'order': 0,
                 'number_label': None, 'text': '', 'asset': None, 'source_refs': []},
            ]}


def scoring():
    return {'items': [
        {'item_id': 'i1', 'kind': 'question', 'owner_node_ids': ['q1a'], 'points_x100': 200, 'status': 'KNOWN'},
        {'item_id': 'i2', 'kind': 'question', 'owner_node_ids': ['q1b'], 'points_x100': 300, 'status': 'KNOWN'},
        {'item_id': 'i3', 'kind': 'question', 'owner_node_ids': ['q2'], 'points_x100': 500, 'status': 'KNOWN'},
    ]}


class NativeBridgeTests(unittest.TestCase):
    def test_composite_question_becomes_material_group_with_scored_children(self):
        questions, unknowns = draft_content_to_native(content(), scoring())
        self.assertEqual(unknowns, [])
        self.assertEqual(len(questions), 2)
        group = questions[0]
        self.assertEqual(group['kind'], 'material_group')
        self.assertEqual(group['section_id'], 's1')
        self.assertEqual([c['local_id'] for c in group['children']], ['q1a', 'q1b'])
        choice = group['children'][0]
        self.assertEqual(choice['kind'], 'single_choice')
        self.assertEqual([o['id'] for o in choice['options']], ['o1', 'o2'])
        self.assertEqual(choice['score_x100'], 200)
        self.assertEqual(group['children'][1]['answer_space_lines'], 1)
        self.assertEqual(questions[1]['kind'], 'short_answer')
        self.assertEqual(questions[1]['score_x100'], 500)

    def test_output_is_valid_against_public_question_schema(self):
        questions, _ = draft_content_to_native(content(), scoring())
        validator = Draft202012Validator(_SCHEMA)
        for question in questions:
            validator.validate(question)

    def test_unmapped_ambiguity_is_reported_not_guessed(self):
        raw = content()
        raw['nodes'] = [n for n in raw['nodes'] if n['node_id'] not in {'o2'}]
        questions, unknowns = draft_content_to_native(raw, scoring())
        self.assertTrue(any('选项不足' in u for u in unknowns))


if __name__ == '__main__':
    unittest.main()