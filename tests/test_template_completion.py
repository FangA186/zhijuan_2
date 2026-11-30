"""Offline checks for AI-completed fields and immutable known constraints."""
import copy
import unittest
from unittest.mock import Mock, patch
from services.workbench.template_completion import apply_completion, missing_fields, queue_completion
from services.workbench.completion_runtime import TemplateCompletionRuntime
from tests.test_workbench_dynamic_structure_kind import structure


def completion_fixture():
    raw = structure((None, 'single_choice'))
    raw['sections'][0]['questions'][1]['score_x100'] = None
    proposal = {'summary': '按已知总分为新试卷补齐题型与缺失小题分值。', 'conflicts': [], 'slots': [],
        'template_completion': [{'question_id': 'q-1', 'kind': 'short_answer', 'score_x100': 100},
                                {'question_id': 'q-2', 'kind': 'single_choice', 'score_x100': 100}]}
    return raw, proposal


class TemplateCompletionTests(unittest.TestCase):
    def test_completes_unknowns_without_mutating_reference(self):
        raw, proposal = completion_fixture()
        before = copy.deepcopy(raw)
        result = apply_completion(raw, proposal)
        self.assertEqual(raw, before)
        self.assertEqual(missing_fields(result), [])
        self.assertEqual(result['sections'][0]['questions'][0]['kind'], 'short_answer')
        self.assertEqual(result['sections'][0]['questions'][1]['score_x100'], 100)

    def test_known_scores_kinds_total_and_ids_cannot_change(self):
        raw, proposal = completion_fixture()
        changes = [lambda p: p['template_completion'][0].update(score_x100=101),
                   lambda p: p['template_completion'][1].update(kind='essay'),
                   lambda p: p['template_completion'][1].update(score_x100=110),
                   lambda p: p['template_completion'].pop(),
                   lambda p: p['template_completion'][1].update(question_id='q-1'),
                   lambda p: p['template_completion'][0].update(answer='private'),
                   lambda p: p.update(conflicts=['无法满足'])]
        for change in changes:
            with self.subTest(change=change):
                bad = copy.deepcopy(proposal); change(bad)
                with self.assertRaises(ValueError): apply_completion(raw, bad)

    def test_parent_sum_is_preserved_and_no_default_equal_split(self):
        raw, _ = completion_fixture()
        parent = raw['sections'][0]['questions'][0]
        parent['kind'] = 'composite'
        parent['children'] = [dict(copy.deepcopy(parent), id=f'child-{i}', kind='short_answer', score_x100=None)
                              for i in range(2)]
        raw['sections'][0]['questions'][1]['score_x100'] = 100
        p = {'summary': '根据父题总分作非均分的规划建议，不改变已知字段。', 'conflicts': [], 'slots': [],
             'template_completion': [{'question_id': f'child-{i}', 'kind': 'short_answer', 'score_x100': score}
                                     for i, score in enumerate([40, 60])]}
        result = apply_completion(raw, p)
        self.assertEqual([q['score_x100'] for q in result['sections'][0]['questions'][0]['children']], [40, 60])
        p['template_completion'][1]['score_x100'] = 70
        with self.assertRaises(ValueError): apply_completion(raw, p)

    def test_unknown_source_labels_are_planned_but_known_aliases_are_preserved(self):
        raw = structure(('vocabulary_explanation', 'translation'))
        self.assertEqual([x['question_id'] for x in missing_fields(raw)], ['q-1'])
        p = {'summary': '将未映射词义解释题规划为简答题，保留原分值。', 'conflicts': [], 'slots': [],
             'template_completion': [{'question_id': 'q-1', 'kind': 'short_answer', 'score_x100': 100}]}
        result = apply_completion(raw, p)
        self.assertEqual(result['sections'][0]['questions'][1]['kind'], 'translation')

    def test_queue_is_async_and_preserves_original_teacher_requirements(self):
        raw, _ = completion_fixture()
        repo = Mock()
        session = {'session_id': 's', 'version': 3, 'state': {'structure': raw},
                   'messages': [{'role': 'user', 'text': '第一题书写；不要作文；课外古诗四首。'}]}
        args = {'changes': {'taught_scope': {'topics': ['词义']}}, 'authorize_generation': True}
        queue_completion(repo, session, 'confirm', args, '确认生成试卷')
        request = repo.admit_message.call_args.kwargs['template_completion']
        self.assertIn('不要作文', request['args']['changes']['additional_prompt'])
        self.assertNotIn('additional_prompt', args['changes'])

    def test_runtime_uses_one_planner_call_and_get_only_reconciliation(self):
        raw, proposal = completion_fixture()
        adapter = Mock()
        runtime = TemplateCompletionRuntime(adapter)
        job = {'job_id': 'j', 'deadline_utc': '2026-10-13T00:00:00+00:00', 'hermes_run_id': 'run_fake',
               'template_completion': {'structure': raw, 'requirements': '书写题', 'args': {'changes': {}}}}
        request = runtime._request(job, {}, '')
        self.assertEqual(request.role, 'planner')
        self.assertEqual(request.max_iterations, 1)
        self.assertEqual(request.input_payload['phase'], 'template_completion')
        import json
        adapter.get_terminal.return_value = {
            'run_id': 'run_fake', 'status': 'completed', 'completed': True, 'partial': False,
            'output': json.dumps(proposal), 'usage': {}}
        self.assertEqual(runtime.reconcile(job, {}, '').status, 'SUCCEEDED')
        adapter.get_terminal.assert_called_once_with('run_fake')
        adapter.run_stage.assert_not_called()

    def test_native_failed_reconciliation_is_terminal_not_another_call(self):
        raw, _ = completion_fixture()
        adapter = Mock(); runtime = TemplateCompletionRuntime(adapter)
        job = {'hermes_run_id': 'run_failed'}
        adapter.get_terminal.return_value = {'run_id': 'run_failed', 'status': 'failed'}
        self.assertEqual(runtime.reconcile(job, {}, '').status, 'FAILED')
        adapter.run_stage.assert_not_called()
