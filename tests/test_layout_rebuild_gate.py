"""A rebuild must carry the applied repair budget and never spend an unapproved call."""
from copy import deepcopy
from unittest import TestCase
from services.draft_first.layout_continuation import rebuild_binding


def layout(applied=0, limit=2, status='COMPLETED', manual=False, review=None):
    return {'job_id': 'j', 'job_kind': 'draft_layout', 'status': status,
            'repair_rounds': applied, 'repair_limit': limit, 'manual_authorized': manual,
            'result': {'visual_review': review if review is not None else
                       {'status': 'BLOCKED', 'applied_repair_rounds': applied}}}


class RebuildGate(TestCase):
    def test_budget_is_inherited_instead_of_restarted(self):
        for applied in (0, 1, 2):
            with self.subTest(applied=applied):
                self.assertEqual(rebuild_binding(layout(applied), False),
                                 {'repair_rounds': applied, 'repair_limit': 2,
                                  'skip_visual_review': True})

    def test_unauthorized_rebuild_never_calls_the_model(self):
        for applied in (0, 2):
            with self.subTest(applied=applied):
                self.assertIs(rebuild_binding(layout(applied), False)['skip_visual_review'], True)

    def test_authorized_rebuild_reviews_with_the_inherited_budget(self):
        budget = rebuild_binding(layout(2), True)
        self.assertEqual(budget, {'repair_rounds': 2, 'repair_limit': 2,
                                  'skip_visual_review': False})

    def test_manual_continuation_keeps_its_own_limit(self):
        self.assertEqual(rebuild_binding(layout(4, 5, manual=True), True),
                         {'repair_rounds': 4, 'repair_limit': 5, 'skip_visual_review': False})

    def test_review_state_wins_over_top_level_rounds(self):
        job = layout(0)
        job['repair_rounds'] = 2
        job['result']['visual_review']['applied_repair_rounds'] = 1
        self.assertEqual(rebuild_binding(job, False)['repair_rounds'], 1)

    def test_unknown_or_foreign_job_is_refused(self):
        for job in (None, {'job_kind': 'generation', 'status': 'COMPLETED'},
                    layout(status='RECONCILING'), layout(status='RUNNING'), {}):
            with self.subTest(job=job), self.assertRaises(ValueError):
                rebuild_binding(job, True)

    def test_missing_budget_defaults_to_the_auto_cap(self):
        job = deepcopy(layout(0))
        job.pop('repair_limit')
        job['result'] = {'visual_review': {'applied_repair_rounds': 1}}
        self.assertEqual(rebuild_binding(job, False)['repair_limit'], 2)
