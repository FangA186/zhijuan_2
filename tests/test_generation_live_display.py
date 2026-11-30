"""No reasoning/private fields or raw JSON may enter teacher public-text streaming."""
import copy
import json
import unittest
from unittest.mock import Mock
from services.workbench.public_text_stream import public_text_fragments
from services.workbench.generation_display import generation_display_fields
from tests.test_student_generation import PUBLIC


class PublicStreamTests(unittest.TestCase):
    def test_incomplete_object_exposes_only_closed_public_text_strings(self):
        raw = '{"public":{"prompt":[{"type":"text","text":"公开片段"},{"type":"text","text":"尚未结束'
        self.assertEqual(public_text_fragments(raw), ['公开片段'])
        self.assertEqual(public_text_fragments(raw + '"'), ['公开片段', '尚未结束'])

    def test_reasoning_private_nested_fake_public_assets_and_tool_arguments_excluded(self):
        value = {'reasoning': 'CHAIN_SECRET', 'private': {'public': {'prompt': [{'type': 'text', 'text': 'ANSWER_SECRET'}]}},
            'public': {'prompt': [{'type': 'text', 'text': 'visible "quoted"\ntext'},
                {'type': 'asset', 'alt': 'ALT_NOT_STREAMED'}],
                'children': [{'prompt': [{'type': 'text', 'text': 'child'}]}],
                'options': [{'id': 'A', 'content': [{'type': 'text', 'text': 'option'}]}]},
            'tool_arguments': {'text': 'TOOL_SECRET'}}
        actual = public_text_fragments(json.dumps(value))
        self.assertEqual(actual, ['visible "quoted"\ntext', 'child', 'option'])
        self.assertNotIn('SECRET', ''.join(actual))

    def test_type_must_be_text_and_duplicate_public_keys_rejected(self):
        self.assertEqual(public_text_fragments('{"public":{"prompt":[{"text":"x","type":"text"}]}}'), ['x'])
        self.assertEqual(public_text_fragments('{"public":{"prompt":[{"text":"x","type":"diagram"}]}}'), [])
        self.assertEqual(public_text_fragments('{"public":{"prompt":[{"type":"text","text":"x","text":"y"}]}}'), [])
        self.assertEqual(public_text_fragments('narration then {"public":{}}'), [])
        self.assertEqual(public_text_fragments('x' * 250001), [])


class DisplayTests(unittest.TestCase):
    def fixture(self):
        raw = '{"reasoning":"SECRET","public":{"prompt":[{"type":"text","text":"实时片段"}]}'
        job = {'job_id': 'j', 'status': 'RUNNING', 'generation_mode': 'student_only',
            'spec_snapshot': {'generation_mode': 'student_only'}, 'slots': [
                {'slot_id': 's1', 'kind': 'short_answer', 'status': 'REVIEW_REQUIRED'},
                {'slot_id': 's2', 'kind': 'short_answer', 'status': 'AUTHORING'},
                {'slot_id': 's3', 'kind': 'short_answer', 'status': 'FAIL'}],
            'run_refs': {'s2': {'author': {'run_id': 'run_current'}}}, 'activity': [
                {'slot_id': 's2', 'role': 'author', 'kind': 'message.delta', 'run_id': 'run_old', 'data': {'delta': 'OLD_PRIVATE'}},
                {'slot_id': 's2', 'role': 'author', 'kind': 'reasoning.delta', 'run_id': 'run_current', 'data': {'delta': 'CHAIN_SECRET'}},
                {'slot_id': 's2', 'role': 'author', 'kind': 'message.delta', 'run_id': 'run_current', 'data': {'delta': raw}}]}
        repo = Mock(); repo.results.return_value = [{'slot_id': 's1', 'candidate': {'public': copy.deepcopy(PUBLIC)}}]
        return job, repo

    def test_validated_completions_failures_and_current_public_stream_are_separate(self):
        job, repo = self.fixture(); display = generation_display_fields(job, repo)['generation_display']
        self.assertEqual([r['number'] for r in display['completed']], [1])
        self.assertEqual(display['failed_numbers'], [3])
        self.assertEqual(display['stream']['number'], 2)
        self.assertEqual(display['stream']['preview'], '实时片段')
        self.assertEqual(display['stream']['public_chars'], 4)
        self.assertNotIn('SECRET', json.dumps(display))
        self.assertNotIn('OLD_PRIVATE', json.dumps(display))

    def test_full_mode_and_private_contaminated_results_are_not_projected(self):
        job, repo = self.fixture(); job['generation_mode'] = job['spec_snapshot']['generation_mode'] = 'full'
        self.assertEqual(generation_display_fields(job, repo), {})
        repo.results.assert_not_called()
        job, repo = self.fixture(); repo.results.return_value[0]['candidate']['private'] = {'answers': ['SECRET']}
        display = generation_display_fields(job, repo)['generation_display']
        self.assertEqual(display['completed'], [])
        self.assertNotIn('SECRET', json.dumps(display))


if __name__ == '__main__': unittest.main()
