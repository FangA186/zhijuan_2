"""Fake-only coverage for dynamic, answer-free TemplateStructureV1 kinds."""
import copy
import unittest

from services.hermes_adapter.schema_validator import SchemaValidationError, validate_template_structure
from services.workbench.structure_worker import _safe_hermes_error_code
from services.workbench.structures import validate_structure
from services.workbench.template_binding import project_structure

KINDS = ("question_group", "picture_choice", "multiple_choice", "listening_fill_in",
         "dialogue_completion", "cloze_multiple_choice", "passage_group", "short_answer",
         "word_bank_fill_in", "guided_writing")


def structure(kinds=KINDS):
    questions = [{"id": f"q-{index}", "number_label": str(index), "kind": kind,
        "score_x100": 100, "source_pages": [1],
        "answer_space": {"lines": None, "height_mm": None}, "children": []}
        for index, kind in enumerate(kinds, 1)]
    total = len(questions) * 100
    return {"schema_version": 1, "template_id": "fake-template", "version": 1,
        "header": {"title": "合成结构", "total_score_x100": total, "duration_minutes": None,
                   "student_fields": [], "source_region": None},
        "layout": {"paper_size": "A4", "columns": 1, "font_size_pt": 12},
        "sections": [{"id": "section-1", "title": "合成大题", "score_x100": total,
                      "questions": questions}],
        "material_groups": [], "unresolved": []}


class DynamicStructureKindTests(unittest.TestCase):
    def test_dynamic_kinds_validate_and_are_preserved_but_block_generation_projection(self):
        value = structure()
        self.assertIs(validate_structure(value), value)
        projected, issues = project_structure(value)
        slots = projected["sections"][0]["slots"]
        expected = {"multiple_choice": "multiple_choice", "dialogue_completion": "fill_blank",
            "cloze_multiple_choice": "single_choice", "short_answer": "short_answer",
            "word_bank_fill_in": "fill_blank", "guided_writing": "essay"}
        for slot, raw_kind in zip(slots, KINDS):
            self.assertEqual(slot.get("source_kind", slot["question_type"]), raw_kind)
            self.assertEqual(slot["question_type"], expected.get(raw_kind, raw_kind))
        self.assertTrue(any(item["code"] == "STRUCTURE_KIND_UNMAPPED" and item["blocking"]
                            for item in issues))

    def test_verified_single_answer_choices_and_writing_map_to_supported_kinds(self):
        kinds = ("listening_multiple_choice", "cloze_multiple_choice",
                 "reading_comprehension_multiple_choice", "writing")
        projected, issues = project_structure(structure(kinds))
        slots = projected["sections"][0]["slots"]
        self.assertEqual([slot["question_type"] for slot in slots],
            ["single_choice", "single_choice", "single_choice", "essay"])
        self.assertEqual([slot["source_kind"] for slot in slots], list(kinds))
        self.assertFalse(any(item["code"] == "STRUCTURE_KIND_UNMAPPED" for item in issues))

        _, canonical_issues = project_structure(structure(("multiple_choice",)))
        self.assertFalse(any(item["code"] == "STRUCTURE_KIND_UNMAPPED" for item in canonical_issues))

    def test_null_kind_stays_unmapped_instead_of_becoming_short_answer(self):
        value = structure((None,))
        projected, issues = project_structure(validate_structure(value))
        self.assertIsNone(projected["sections"][0]["slots"][0]["question_type"])
        self.assertTrue(any(item["code"] == "STRUCTURE_KIND_UNMAPPED" and item["blocking"]
                            for item in issues))

    def test_existing_private_score_id_and_material_checks_remain(self):
        value = structure(("picture_choice", "dialogue_completion"))
        private = copy.deepcopy(value)
        private["sections"][0]["questions"][0]["answer"] = "forbidden"
        with self.assertRaisesRegex(ValueError, "TemplateStructureV1 schema invalid"):
            validate_structure(private)

        duplicate = copy.deepcopy(value)
        duplicate["sections"][0]["questions"][1]["id"] = duplicate["sections"][0]["questions"][0]["id"]
        with self.assertRaisesRegex(ValueError, "ID 重复"):
            validate_structure(duplicate)

        bad_score = copy.deepcopy(value)
        bad_score["sections"][0]["questions"][0]["score_x100"] = 200
        with self.assertRaisesRegex(ValueError, "小题分值合计"):
            validate_structure(bad_score)

        bad_group = copy.deepcopy(value)
        bad_group["material_groups"] = [{"id": "m1", "question_ids": ["missing"], "source_pages": [1]}]
        with self.assertRaisesRegex(ValueError, "不存在的小题"):
            validate_structure(bad_group)

    def test_schema_error_keeps_only_safe_field_path_and_worker_keeps_safe_code(self):
        invalid = structure(("picture_choice",))
        invalid["sections"][0]["questions"][0]["kind"] = 7
        with self.assertRaises(SchemaValidationError) as caught:
            validate_template_structure(invalid)
        diagnostic = "HERMES_OUTPUT_INVALID:" + caught.exception.diagnostic_code
        self.assertEqual(diagnostic, "HERMES_OUTPUT_INVALID:TemplateStructureV1:type:sections/0/questions/0/kind")
        self.assertEqual(_safe_hermes_error_code(diagnostic), diagnostic)
        self.assertEqual(_safe_hermes_error_code("HERMES_OUTPUT_INVALID:secret\nanswer"),
                         "HERMES_RESULT_UNCONFIRMED")


    def test_nested_child_inherits_material_group_and_rejects_cross_group_conflict(self):
        val = structure(("composite", "short_answer"))
        val["sections"][0]["questions"][0]["children"] = [
            {"id": "q-1a", "number_label": "(1)", "kind": "single_choice", "score_x100": 50,
             "source_pages": [1], "material_group_id": "mg-1", "answer_space": {"lines": None, "height_mm": None}, "children": []},
            {"id": "q-1b", "number_label": "(2)", "kind": "short_answer", "score_x100": 50,
             "source_pages": [1], "material_group_id": "mg-1", "answer_space": {"lines": None, "height_mm": None}, "children": []},
        ]
        val["sections"][0]["questions"][0]["material_group_id"] = "mg-1"
        val["sections"][0]["questions"][0]["score_x100"] = 100
        val["material_groups"] = [{"id": "mg-1", "question_ids": ["q-1"], "source_pages": [1]}]
        self.assertIs(validate_structure(val), val)

        conflict = copy.deepcopy(val)
        conflict["sections"][0]["questions"][0]["children"][0]["material_group_id"] = "mg-other"
        with self.assertRaisesRegex(ValueError, "绑定冲突"):
            validate_structure(conflict)


if __name__ == "__main__":
    unittest.main()

