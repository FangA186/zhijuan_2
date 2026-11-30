"""Render failure summaries must say what is wrong and whether a retry can help."""
import unittest

from services.workbench.render_failure_summary import layout_failure_summary


class RenderFailureSummaryTests(unittest.TestCase):
    def test_capacity_failure_is_not_described_as_retryable(self):
        report = {'status': 'UNSUPPORTED', 'issues': [
            {'code': 'QUESTION_REGION_CAPACITY', 'owner': 'mg_reading_i', 'net_points': 140.4},
            {'code': 'QUESTION_REGION_CAPACITY', 'owner': 'q5', 'net_points': 46.8}]}
        summary = layout_failure_summary(report)
        self.assertIn('超出版式容量', summary)
        self.assertIn('重渲染同样不会通过', summary)
        self.assertIn('mg_reading_i', summary)
        self.assertIn('q5', summary)

    def test_unknown_failure_uses_generic_wording(self):
        summary = layout_failure_summary({'status': 'FAIL', 'issues': [{'code': 'LAYOUT_X'}]})
        self.assertIn('未登记学生卷文件', summary)
        self.assertNotIn('超出版式容量', summary)

    def test_missing_report_still_returns_a_sentence(self):
        self.assertTrue(layout_failure_summary(None))


if __name__ == '__main__':
    unittest.main()


class ReflowSummaryTests(unittest.TestCase):
    def test_reflowed_file_does_not_claim_a_normal_generation(self):
        from services.workbench.render_failure_summary import render_success_summary
        summary = render_success_summary({'pagination_matches_source': False}, 3, False, True)
        self.assertIn('重新分页', summary)
        self.assertIn('需复核', summary)
        self.assertIn('3 道题', summary)

    def test_normal_generation_keeps_original_wording(self):
        from services.workbench.render_failure_summary import render_success_summary
        summary = render_success_summary({'pagination_matches_source': True}, 0, False, True)
        self.assertIn('学生试卷文件已生成', summary)
