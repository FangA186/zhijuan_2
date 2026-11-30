"""Tests for manual per-question scoring starting from scoring_revision=0."""
from unittest import TestCase

from services.draft_first.manual_scoring import apply_manual_scoring
from services.draft_first.repository_scoring import DraftScoringMixin
from services.draft_first.scoring import calculate_totals
from services.draft_first.validation import DraftValidationError
from tools.replay_fault_fixtures import make_node, make_paper


class ManualScoringFromZeroTests(TestCase):
    def _doc(self):
        return make_paper('测试卷', [
            make_node('s1', 'section', None, 0, '一、基础积累'),
            make_node('q1', 'question', 's1', 0, '题目1', number_label='1'),
            make_node('q2', 'question', 's1', 1, '题目2', number_label='2'),
        ])

    def test_manual_skeleton_applies_valid_scores_and_computes_total(self):
        doc = self._doc()
        basis = DraftScoringMixin()._manual_skeleton(doc)
        plan = apply_manual_scoring(doc, basis, None, {'q:q1': 500, 'q:q2': 1000}, {})
        self.assertEqual(plan['revision'], 1)
        self.assertEqual(plan['status'], 'PROPOSED')
        self.assertEqual(calculate_totals(plan)['maximum_x100'], 1500)

    def test_manual_skeleton_rejects_missing_or_negative_scores(self):
        doc = self._doc()
        basis = DraftScoringMixin()._manual_skeleton(doc)
        with self.assertRaises(DraftValidationError):
            apply_manual_scoring(doc, basis, None, {'q:q1': 500}, {})
        with self.assertRaises(DraftValidationError):
            apply_manual_scoring(doc, basis, None, {'q:q1': -100, 'q:q2': 500}, {})
