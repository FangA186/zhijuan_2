"""Continuation must bind the paused candidate, content revision and version."""
from copy import deepcopy
from unittest import TestCase
from services.draft_first.layout_continuation import continuation_binding
from services.workbench.repository import WorkbenchConflict


def paused():
    content = {'revision': 3, 'title': '卷', 'nodes': []}
    return {'job_id': 'j', 'job_kind': 'draft_layout', 'status': 'PAUSED',
            'input': {'content': deepcopy(content)},
            'result': {'candidate_sha256': 'a' * 64,
                       'visual_review': {'status': 'PAUSED', 'can_continue': True,
                           'candidate_sha256': 'a' * 64, 'content_revision': 3,
                           'applied_repair_rounds': 2}},
            'repair_rounds': 2}


class Continuation(TestCase):
    def test_exact_paused_candidate_gets_only_three_manual_rounds(self):
        binding = continuation_binding(paused(), paused()['input']['content'], 3, 'a' * 64)
        self.assertEqual(binding, {'applied_repair_rounds': 2, 'repair_limit': 5})

    def test_stale_content_candidate_version_or_unapproved_review_is_refused(self):
        job = paused()
        for args in ((job, {**job['input']['content'], 'revision': 4}, 3, 'a' * 64),
                     (job, job['input']['content'], 4, 'a' * 64),
                     (job, job['input']['content'], 3, 'b' * 64),
                     ({**job, 'status': 'COMPLETED'}, job['input']['content'], 3, 'a' * 64),
                     ({**job, 'result': {'visual_review': {**job['result']['visual_review'],
                                                            'can_continue': False}}},
                      job['input']['content'], 3, 'a' * 64)):
            with self.subTest(args=args), self.assertRaises(WorkbenchConflict):
                continuation_binding(*args)

    def test_paused_job_error_message_is_user_actionable(self):
        with self.assertRaisesRegex(WorkbenchConflict, '确认'):
            continuation_binding(paused(), paused()['input']['content'], 3, 'b' * 64)
