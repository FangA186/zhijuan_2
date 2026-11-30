import unittest

from services.blueprint.rules import validate_score_balance


class ItemScoreBalanceTests(unittest.TestCase):
    def test_heterogeneous_item_scores_count_towards_total(self):
        sections = [{"count": 2, "score_each_x100": 300, "item_scores_x100": [300, 700]}]
        ok, actual, difference = validate_score_balance(sections, 1000)
        self.assertTrue(ok)
        self.assertEqual(actual, 1000)
        self.assertEqual(difference, 0)

    def test_uniform_sections_keep_old_math(self):
        sections = [{"count": 24, "score_each_x100": 200}]
        ok, actual, _ = validate_score_balance(sections, 4800)
        self.assertTrue(ok)
        self.assertEqual(actual, 4800)

    def test_mismatch_still_reported(self):
        sections = [{"count": 2, "score_each_x100": 300, "item_scores_x100": [300, 700]}]
        ok, actual, difference = validate_score_balance(sections, 900)
        self.assertFalse(ok)
        self.assertEqual(actual, 1000)
        self.assertEqual(difference, -100)


if __name__ == "__main__":
    unittest.main()
