"""Model operation shape must match the trusted edit executor."""
import json
from pathlib import Path
from unittest import TestCase
from jsonschema import Draft202012Validator
from tests.draft_fixture import node


class EditorOperationContract(TestCase):
    def setUp(self):
        self.validator = Draft202012Validator(json.loads(
            Path('contracts/paper-operation-v1.schema.json').read_text()))

    def test_flattened_live_failure_is_rejected_before_execution(self):
        bad = {'operations': [{'op': 'insert_node', 'kind': 'question',
            'node_id': 'new-q', 'parent_id': 's1', 'order': 2, 'text': '新题'}]}
        self.assertTrue(list(self.validator.iter_errors(bad)))

    def test_complete_nested_question_and_answer_space_are_accepted(self):
        payload = {'operations': [
            {'op': 'insert_node', 'node': node('new-q', 'question', 's1', 2, '新题')},
            {'op': 'insert_node', 'node': node('new-as', 'answer_space', 'new-q', 0, '__\n__')}]}
        self.validator.validate(payload)

    def test_private_or_incomplete_new_node_is_rejected(self):
        for mutation in ('answer', 'missing_asset'):
            value = node('new-q', 'question', 's1', 2, '新题')
            if mutation == 'answer':
                value['answer'] = '私有答案'
            else:
                value.pop('asset')
            self.assertTrue(list(self.validator.iter_errors(
                {'operations': [{'op': 'insert_node', 'node': value}]})))

    def test_ask_and_exact_fragment_replacement_remain_valid(self):
        self.validator.validate({'answer': '只读回答', 'citations': ['q1']})
        self.validator.validate({'operations': [{'op': 'replace_text', 'node_id': 'q1',
            'old_text': '唯一片段', 'text': '替换片段'}]})
