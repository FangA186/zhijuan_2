import unittest

from services.workbench.layout_binding_suggestions import suggestions


class LayoutBindingSuggestionTests(unittest.TestCase):
    def setUp(self):
        self.structure = {"header": {"title": "试卷", "total_score_x100": 500, "duration_minutes": 60,
                "student_fields": [], "source_region": None}, "unresolved": [],
            "sections": [{"id": "read", "title": "阅读", "score_x100": 500,
                "questions": [{"id": "question-12", "number_label": "第12题", "kind": "short_answer",
                    "score_x100": 500, "children": []}]}], "material_groups": []}
        self.layout = {"layout": {"pages": [{"elements": [{"role": "question",
            "question_ref": "src:photo:p1:q12", "number_label_candidate": "12."}]}]}}
        self.generation = {"plan_snapshot": {"slots": [{"template_slot_id": "read:slot:1",
            "kind": "short_answer", "score_x100": 500}]}}

    def test_exact_label_and_confirmed_projection_slot_are_suggested(self):
        value = suggestions(self.layout, self.structure, self.generation)
        self.assertEqual(value["src:photo:p1:q12"]["structure_question_id"], "question-12")
        self.assertEqual(value["src:photo:p1:q12"]["template_slot_id"], "read:slot:1")

    def test_plan_mismatch_or_ambiguous_number_label_is_not_guessed(self):
        self.generation["plan_snapshot"]["slots"][0]["score_x100"] = 400
        self.assertEqual(suggestions(self.layout, self.structure, self.generation), {})
        self.generation["plan_snapshot"]["slots"][0]["score_x100"] = 500
        duplicate = {**self.structure, "sections": self.structure["sections"] + [
            {"id": "other", "title": "其他", "score_x100": 500,
             "questions": [{"id": "other-12", "number_label": "12", "kind": "short_answer",
                 "score_x100": 500, "children": []}]}]}
        self.assertEqual(suggestions(self.layout, duplicate, self.generation), {})


if __name__ == "__main__":
    unittest.main()
