"""Two-round gate, pause/continue state and mechanical-FAIL isolation."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from tests.test_draft_container_binding import sample
from services.draft_first.canonical_student_word import STRATEGY
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.layout_review_loop import reviewed_layout


class Jobs:
    def __init__(self, job):
        self.job = job

    def get_by_job_id(self, identifier):
        return deepcopy(self.job)

    def replace(self, job, version):
        assert version == self.job['version']
        self.job = {**deepcopy(job), 'version': version + 1}
        return deepcopy(self.job)


class Drafts:
    def __init__(self):
        self.finished = None

    def finish_layout(self, job, status, error, result=None):
        self.finished = {'status': status, 'error': error, 'result': result, 'job': job}


def review(status='REVIEW', edits=None, issues=None, usage=None):
    return {'status': status, 'issues': issues or [], 'edits': edits or [],
            'usage': usage or {'prompt_tokens': 10, 'completion_tokens': 5,
                               'total_tokens': 15, 'runs': 1}, 'audit': [], 'error': None}


EDIT = [{'target': 'node', 'id': 'different-alpha',
         'format': {'font_size_pt': 12, 'option_layout': 'horizontal'}}]


class Loop(TestCase):
    def run_loop(self, reviews, previews=None, quality='PASS', rounds=0, canonical=False):
        raw, content, proposal = sample()
        content['revision'] = 1
        compiled = compile_container_binding(raw, content, proposal)
        if canonical:
            compiled = {'strategy': STRATEGY, 'binding_hash': compiled['binding_hash'],
                        'content_revision': content['revision']}
        job = {'job_id': 'j', 'session_id': 's', 'status': 'RUNNING', 'version': 1,
               'input': {'content': content, 'source': {'storage_key': 'source'}},
               'attempts': [], 'usage': {}, 'repair_rounds': rounds, 'visual_review': {}}
        jobs = Jobs(job)
        drafts = Drafts()
        output = {'compiled': compiled, 'previews': [],
                  'quality': {'status': quality, 'issues': ['机械问题'] if quality != 'PASS' else []},
                  'candidate_sha256': 'a' * 64, 'review_pdf_bytes': {}}
        previews = previews or []

        def build(*args):
            candidate = previews.pop(0)
            return {**output, 'compiled': compiled, 'candidate_sha256': candidate}

        def update(**values):
            return jobs.replace({**jobs.job, **values}, jobs.job['version'])

        with patch('services.draft_first.layout_review_loop.review_layout_pages',
                   side_effect=reviews) as called, \
             patch('services.draft_first.layout_review_loop.build_preview', side_effect=build):
            reviewed_layout(job, {'content': content}, b'', compiled, output,
                            SimpleNamespace(root=None), None, update,
                            lambda event: None, jobs, 'j', drafts)
        return jobs.job, drafts.finished, called.call_count

    def test_original_word_reports_substantive_issues_without_a_repair_or_continuation(self):
        issue = {'page': 1, 'message': '表格和第2题题干分开，无法确定该表所属题目'}
        job, finished, calls = self.run_loop([review(issues=[issue])], canonical=True, rounds=2)
        self.assertEqual(calls, 1)
        self.assertNotIn('review_proposal', job)
        self.assertEqual(finished['status'], 'COMPLETED')
        visual = finished['result']['visual_review']
        self.assertEqual(visual['status'], 'REVIEW')
        self.assertEqual(visual['issues'], [{**issue, 'source': 'AI'}])
        self.assertEqual(visual['applied_repair_rounds'], 2)
        self.assertFalse(visual['can_continue'])

    def test_original_word_rejects_untrusted_edits_and_accepts_clean_review(self):
        job, finished, calls = self.run_loop([review(edits=EDIT)], canonical=True)
        self.assertEqual(calls, 1)
        self.assertNotIn('review_proposal', job)
        self.assertEqual(finished['result']['visual_review']['status'], 'BLOCKED')
        _, finished, calls = self.run_loop([review('PASS')], canonical=True)
        self.assertEqual(calls, 1)
        self.assertEqual(finished['status'], 'COMPLETED')

    def test_final_pass_completes_only_after_an_actual_review(self):
        job, finished, calls = self.run_loop([review('PASS')])
        self.assertEqual(calls, 1)
        self.assertEqual(finished['status'], 'COMPLETED')
        self.assertEqual(finished['result']['visual_review']['status'], 'PASS')
        self.assertEqual(finished['result']['visual_review']['applied_repair_rounds'], 0)

    def test_two_applied_repairs_then_persistent_pause_without_a_third_edit(self):
        job, finished, calls = self.run_loop(
            [review(edits=EDIT, issues=[{'page': 1, 'message': '选项竖排'}]),
             review(edits=EDIT, issues=[{'page': 1, 'message': '留白不足'}]),
             review(edits=EDIT, issues=[{'page': 2, 'message': '仍有问题'}])],
            previews=['b' * 64, 'c' * 64])
        self.assertEqual(calls, 3)
        self.assertEqual(finished['status'], 'PAUSED')
        visual = finished['result']['visual_review']
        self.assertEqual(visual['applied_repair_rounds'], 2)
        self.assertTrue(visual['can_continue'])
        self.assertEqual(visual['candidate_sha256'], 'c' * 64)
        self.assertIn('tokens', visual['blocked_reason'])

    def test_paused_job_at_gate_refuses_another_automatic_repair(self):
        job, finished, calls = self.run_loop([review(edits=EDIT, issues=[{'page': 1, 'message': '仍未修复'}])],
                                             rounds=2)
        self.assertEqual(calls, 1)
        self.assertEqual(finished['status'], 'PAUSED')
        self.assertEqual(finished['result']['visual_review']['applied_repair_rounds'], 2)

    def test_ai_pass_cannot_override_mechanical_fail(self):
        job, finished, calls = self.run_loop([review('PASS')], quality='FAIL')
        self.assertEqual(finished['status'], 'FAILED')
        self.assertEqual(finished['result']['visual_review']['status'], 'BLOCKED')
        self.assertIn('不能把FAIL改为PASS', finished['error'])

    def test_unknown_result_is_reconciled_once_and_not_reissued(self):
        job, finished, calls = self.run_loop([review('UNKNOWN', usage={})])
        self.assertEqual(calls, 1)
        self.assertEqual(finished['status'], 'RECONCILING')
        self.assertEqual(finished['result']['visual_review']['status'], 'UNKNOWN')

    def test_review_without_allowed_edits_stops_instead_of_spending_again(self):
        job, finished, calls = self.run_loop([review(issues=[{'page': 1, 'message': '无法修复的溢出'}])])
        self.assertEqual(calls, 1)
        self.assertEqual(finished['status'], 'FAILED')
        visual = finished['result']['visual_review']
        self.assertEqual(visual['status'], 'BLOCKED')
        self.assertFalse(visual['can_continue'])
