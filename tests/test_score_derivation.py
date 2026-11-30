import unittest

from services.workbench.score_derivation import derive_section_scores


def section(total, scores):
    return {"title": "二、非选择题", "score_x100": total,
            "questions": [{"id": f"q{i}", "score_x100": score} for i, score in enumerate(scores, 25)]}


class ScoreDerivationTests(unittest.TestCase):
    def test_all_missing_is_split_with_remainder_on_last(self):
        value = section(5200, [None, None, None, None])
        self.assertEqual(derive_section_scores([value])[0]["rule"], "EQUAL_SPLIT_REMAINDER_LAST")
        self.assertEqual([q["score_x100"] for q in value["questions"]], [1300] * 4)

    def test_remainder_goes_to_last_question(self):
        value = section(1000, [None, None, None])
        derive_section_scores([value])
        self.assertEqual([q["score_x100"] for q in value["questions"]], [333, 333, 334])

    def test_existing_scores_are_never_overwritten(self):
        value = section(1000, [400, None, 200])
        derive_section_scores([value])
        self.assertEqual([q["score_x100"] for q in value["questions"]], [400, 400, 200])

    def test_section_without_total_is_left_alone(self):
        value = section(None, [None, None])
        self.assertEqual(derive_section_scores([value]), [])

    def test_impossible_split_is_left_for_teacher(self):
        value = section(100, [99, None, None])
        self.assertEqual(derive_section_scores([value]), [])


if __name__ == "__main__":
    unittest.main()
