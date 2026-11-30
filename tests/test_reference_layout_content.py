"""Focused source-label behavior for final layout filling."""
import unittest

from services.workbench.reference_layout_content import generated_content


class ReferenceLayoutContentTests(unittest.TestCase):
    def test_generated_order_does_not_replace_source_parent_child_label(self):
        job = {"spec_snapshot": {"confirmed_template": {"structure_version": 1}},
            "plan_snapshot": {"slots": [{"slot_id": "slot_1", "template_slot_id": "s:q1",
                "kind": "short_answer", "score_x100": 100}]}}
        rows = [{"slot_id": "slot_1", "candidate": {"public": {
            "kind": "short_answer", "template_slot_id": "s:q1", "order": 23,
            "score_x100": 100, "prompt": [{"type": "text", "text": "请作答"}],
            "options": [], "answer_space_lines": 1}}}]
        structure = {"sections": [{"questions": [{"id": "q12", "number_label": "12.",
            "children": [{"id": "q12-1", "number_label": "(1)", "score_x100": 100,
                          "answer_space": {"lines": 1, "height_mm": None}, "children": []}]}]}]}
        lock = {"structure_version": 1, "question_bindings": [{"question_ref": "source-q12-1",
            "structure_question_id": "q12-1", "template_slot_id": "s:q1"}]}
        output = generated_content(job, rows, lock, structure)
        text = output["questions"][0]["text"]
        self.assertTrue(text.startswith("(1)（1分）"))
        self.assertNotIn("第23题", text)
        self.assertIn("请作答", text)


if __name__ == "__main__": unittest.main()
