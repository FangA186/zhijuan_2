import unittest

from services.exam.template_structure import _safe_slot


def slot(kind, score=200):
    return {"question_type": kind, "score_x100": score, "slot_id": "s1", "order": 1}


class KindAliasTests(unittest.TestCase):
    def test_parser_only_kinds_become_supported_kinds(self):
        self.assertEqual(_safe_slot(slot("constructed_response"), 1)["kind"], "short_answer")
        self.assertEqual(_safe_slot(slot("composite"), 1)["kind"], "short_answer")

    def test_math_parser_kinds_become_supported_kinds(self):
        for raw, canonical in (("fill_in_blank", "fill_blank"), ("diagram_based_fill_in", "fill_blank"),
                               ("measurement_and_fill_in", "fill_blank"), ("comparison", "short_answer"),
                               ("diagram_based_multiple_choice", "multiple_choice"),
                               ("written_calculation", "solution"), ("calculation", "solution"),
                               ("diagram_based_operation", "solution"), ("drawing", "solution"),
                               ("word_problem", "solution")):
            self.assertEqual(_safe_slot(slot(raw), 1)["kind"], canonical)

    def test_english_parser_kinds_become_supported_kinds(self):
        for raw, canonical in (("multiple_choice_cloze", "multiple_choice"),
                               ("multiple_choice_completion", "fill_blank"),
                               ("open_response", "short_answer"), ("letter_selection", "multiple_choice"),
                               ("listening_word_choice", "multiple_choice"), ("word_ordering", "short_answer")):
            self.assertEqual(_safe_slot(slot(raw), 1)["kind"], canonical)

    def test_supported_kinds_are_unchanged(self):
        for kind in ("single_choice", "multiple_choice", "true_false", "fill_blank", "solution", "short_answer", "essay"):
            self.assertEqual(_safe_slot(slot(kind), 1)["kind"], kind)

    def test_unknown_kind_is_still_rejected(self):
        with self.assertRaisesRegex(ValueError, "模板题槽题型或分值无效"):
            _safe_slot(slot("mystery_kind"), 1)


if __name__ == "__main__":
    unittest.main()
