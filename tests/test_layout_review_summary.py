import unittest

from services.workbench.layout_review_summary import review_counts, review_reason


def layout(elements):
    return {"pages": [{"page": 1, "elements": elements}]}


class LayoutReviewSummaryTests(unittest.TestCase):
    def test_unknown_elements_are_counted(self):
        counts = review_counts(layout([{"role": "unknown", "type": "text"}, {"role": "question", "type": "text"}]))
        self.assertEqual(counts["blockers"], {"未分类元素": 1})

    def test_unsupported_element_type_is_reported(self):
        counts = review_counts(layout([{"role": "question", "type": "image"}]))
        self.assertEqual(counts["blockers"], {"不支持的元素类型": 1})

    def test_excluded_without_reason_is_reported(self):
        counts = review_counts(layout([{"role": "excluded", "type": "text"}]))
        self.assertEqual(counts["blockers"], {"排除理由缺失": 1})

    def test_clean_layout_has_no_reason(self):
        self.assertIsNone(review_reason(layout([{"role": "question", "type": "text"}])))
        self.assertIn("未分类元素 1", review_reason(layout([{"role": "unknown", "type": "text"}])))


if __name__ == "__main__":
    unittest.main()
