"""Regression boundaries found while completing the visual-review handoff."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from services.draft_first.layout_review_history import append_audit, inherited_history
from services.draft_first.layout_visual_review import review_layout_pages
from services.draft_first.runtime import DraftRuntime
from tests.test_layout_visual_chain import Chain, PASS_PAYLOAD, Runtime
from services.draft_first.layout_review_loop import reviewed_layout
from tests.test_layout_review_loop import EDIT


class CompletionEdges(TestCase):
    def test_reviewer_receives_authorized_materials_without_changing_other_roles(self):
        for role in ('layout_visual_reviewer', 'paper_editor', 'draft_author'):
            job = {'active_request': {'role': role, 'schema': 'layout-visual-review-v1',
                   'task_ref': 't', 'deadline': '2026-11-15T00:00:00Z',
                   'payload': {'material_paths': ['source.docx', 'candidate.docx']}},
                   'input': {'material_paths': ['author.docx']}}
            request = DraftRuntime()._request(job)
            self.assertEqual(request.material_paths, ('source.docx', 'candidate.docx')
                             if role == 'layout_visual_reviewer' else ('author.docx',)
                             if role == 'draft_author' else ())

    def test_history_is_copied_and_bound_to_reviewed_candidate(self):
        entries = append_audit([], [{'calls': []}], job_id='j', candidate='a'*64, revision=3, rounds=2)
        job = {'result': {'review_audit': entries, 'visual_review': {'usage': {'total_tokens': 21}}}}
        history = inherited_history(job)
        history['review_audit'][0]['calls'].append('changed')
        self.assertEqual(entries[0]['calls'], [])
        self.assertEqual(entries[0]['candidate_sha256'], 'a'*64)
        self.assertEqual(entries[0]['applied_repair_rounds'], 2)
        self.assertEqual(history['review_usage']['total_tokens'], 21)

    def test_unknown_success_payload_cannot_become_pass(self):
        payload = deepcopy(PASS_PAYLOAD); payload['status'] = 'UNSUPPORTED'
        runtime = lambda _: SimpleNamespace(status='SUCCEEDED', payload=payload, usage={}, error_code=None)
        with patch('services.draft_first.layout_review_inputs._page_count', return_value=1), \
             patch('services.draft_first.layout_visual_review.build_vision_inputs', return_value=[]):
            value = review_layout_pages(runtime, b'', b'', allowed={}, content_revision=1,
                candidate_sha256='a'*64, repair_rounds=0, previous_issues=[],
                mechanical_issues=[], material_paths=[])
        self.assertEqual(value['status'], 'FAILED')

    def test_repeated_identical_edit_stops_instead_of_charging_again(self):
        job, content, compiled, jobs, drafts, output, update = Chain().build()
        payload = deepcopy(PASS_PAYLOAD)
        payload.update(status='REVIEW', tool_edits=EDIT,
                       issues=[{'page': 1, 'message': 'spacing'}])
        runtime = Runtime(payload)
        def render(_job, _data, _source, sealed, _store):
            return {**output, 'compiled': sealed, 'candidate_sha256': 'b'*64}
        with patch('services.draft_first.layout_review_inputs._page_count', return_value=1), \
             patch('services.draft_first.layout_visual_review.build_vision_inputs', return_value=[]), \
             patch('services.draft_first.layout_review_loop.build_preview', side_effect=render):
            reviewed_layout(job, {'content': content}, b'', compiled, output,
                SimpleNamespace(root=None), runtime, update, lambda _: None, jobs, 'j', drafts)
        self.assertEqual(len(runtime.calls), 2)
        self.assertEqual(drafts.finished['status'], 'FAILED')
        self.assertIn('未产生变化', drafts.finished['error'])
        self.assertEqual(jobs.job['repair_rounds'], 1)
