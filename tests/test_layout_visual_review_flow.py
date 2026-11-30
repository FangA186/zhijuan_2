"""Page coverage, batching and review-result merge tests (no model calls)."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from services.draft_first.layout_review_inputs import review_plans
from services.draft_first.layout_visual_review import review_layout_pages


def dispatch_result(payload, usage=None):
    return SimpleNamespace(status='SUCCEEDED', payload=payload,
                           usage=usage or {'prompt_tokens': 2, 'completion_tokens': 1, 'total_tokens': 3},
                           error_code=None)


class Plans(TestCase):
    def test_four_source_and_six_output_are_one_full_page_batch(self):
        with patch('services.draft_first.layout_review_inputs._page_count', side_effect=[4, 6]):
            plans, source, output = review_plans(b's', b'o')
        self.assertEqual((source, output), (4, 6))
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]['source_pages'], [1, 2, 3, 4])
        self.assertEqual(plans[0]['output_pages'], [1, 2, 3, 4, 5, 6])

    def test_long_output_is_split_without_dropping_pages(self):
        with patch('services.draft_first.layout_review_inputs._page_count', side_effect=[4, 20]):
            plans, _, _ = review_plans(b's', b'o')
        self.assertEqual(len(plans), 3)
        self.assertEqual(plans[-1]['output_pages'], [17, 18, 19, 20])

    def test_too_many_source_pages_stop_instead_of_sampling(self):
        with patch('services.draft_first.layout_review_inputs._page_count', side_effect=[12, 1]):
            with self.assertRaisesRegex(ValueError, '未丢页'):
                review_plans(b's', b'o')


class Review(TestCase):
    def run_review(self, returned, *, review_only=False):
        calls = []

        def dispatch(payload):
            calls.append(payload)
            return returned

        with patch('services.draft_first.layout_review_inputs._page_count', side_effect=[1, 1]), \
             patch('services.draft_first.layout_review_inputs.build_vision_inputs', return_value=[]), \
             patch('services.draft_first.layout_visual_review.build_vision_inputs', return_value=[]):
            out = review_layout_pages(dispatch, b's', b'o',
                allowed={'node_ids': ['n1'], 'header_ids': ['h1'], 'review_only': review_only},
                content_revision=2, candidate_sha256='a' * 64, repair_rounds=0,
                previous_issues=[], mechanical_issues=[], material_paths=[])
        return out, calls

    def test_exact_coverage_and_pass_are_merged_with_usage(self):
        out, calls = self.run_review(dispatch_result({
            'status': 'PASS', 'issues': [], 'source_pages_checked': [1],
            'output_pages_checked': [1], 'tool_edits': [], 'tool_audit': []}))
        self.assertEqual(out['status'], 'PASS')
        self.assertEqual(out['usage']['total_tokens'], 3)
        self.assertEqual(out['usage']['runs'], 1)
        self.assertEqual(len(calls), 1)

    def test_missing_page_coverage_is_failed_not_pass(self):
        out, _ = self.run_review(dispatch_result({
            'status': 'PASS', 'issues': [], 'source_pages_checked': [],
            'output_pages_checked': [1], 'tool_edits': []}))
        self.assertEqual(out['status'], 'FAILED')
        self.assertIn('覆盖', out['error'])

    def test_pass_with_edits_and_review_without_issues_are_rejected(self):
        out, _ = self.run_review(dispatch_result({
            'status': 'PASS', 'issues': [], 'source_pages_checked': [1],
            'output_pages_checked': [1],
            'tool_edits': [{'target': 'node', 'id': 'n1', 'format': {'font_size_pt': 11}}]}))
        self.assertEqual(out['status'], 'FAILED')
        out, _ = self.run_review(dispatch_result({
            'status': 'REVIEW', 'issues': [], 'source_pages_checked': [1],
            'output_pages_checked': [1], 'tool_edits': []}))
        self.assertEqual(out['status'], 'FAILED')

    def test_review_issues_are_retained_for_the_repair_loop(self):
        out, _ = self.run_review(dispatch_result({
            'status': 'REVIEW', 'issues': [{'page': 1, 'message': '选项仍竖排'}],
            'source_pages_checked': [1], 'output_pages_checked': [1],
            'tool_edits': [{'target': 'node', 'id': 'n1',
                            'format': {'option_layout': 'horizontal'}}]}))
        self.assertEqual(out['status'], 'REVIEW')
        self.assertEqual(out['issues'][0]['message'], '选项仍竖排')
        self.assertEqual(len(out['edits']), 1)

    def test_original_word_review_rejects_format_edits_even_without_native_tools(self):
        out, calls = self.run_review(dispatch_result({
            'status': 'REVIEW', 'issues': [{'page': 1, 'message': '题面被遮挡'}],
            'source_pages_checked': [1], 'output_pages_checked': [1],
            'tool_edits': [{'target': 'node', 'id': 'n1', 'format': {'space_after_pt': 4}}],
        }), review_only=True)
        self.assertEqual(calls[0]['fidelity_policy'], 'original_word_inplace')
        self.assertEqual(out['status'], 'FAILED')
        self.assertEqual(out['edits'], [])

    def test_unknown_is_not_retried(self):
        out, calls = self.run_review(SimpleNamespace(status='UNKNOWN', payload=None,
                                                     usage={}, error_code='DSH_TIMEOUT'))
        self.assertEqual(out['status'], 'UNKNOWN')
        self.assertEqual(len(calls), 1)
