import unittest

from services.exam.template_structure import safe_template_structure
from services.workbench.template_binding import apply_template_kind_mappings, project_structure


def legacy_structure():
    kinds = ["listening_image_selection", "listening_multiple_choice"]
    return {"schema_version": 1, "template_id": "legacy-template", "version": 1,
        "header": {"title": "", "total_score_x100": 200, "duration_minutes": None,
            "student_fields": [], "source_region": None},
        "layout": {"paper_size": None, "columns": None, "font_size_pt": None},
        "sections": [{"id": "listen", "title": "听力测试", "score_x100": 200, "questions": [
            {"id": f"q{i}", "number_label": str(i), "kind": kind, "score_x100": 100,
             "source_pages": [1], "answer_space": {"lines": None, "height_mm": None}, "children": []}
            for i, kind in enumerate(kinds, 1)]}], "material_groups": [],
        "unresolved": [{"field": name, "reason": "旧版未保存"} for name in (
            "header.title", "header.duration_minutes", "header.student_fields", "header.source_region",
            "layout.paper_size", "layout.columns", "layout.font_size_pt",
            "sections[*].questions[*].answer_space.lines", "sections[*].questions[*].answer_space.height_mm")]}


class LegacyTemplateRehydrateTests(unittest.TestCase):
    def test_old_canonical_metadata_is_rebuilt_from_raw_scores_without_clearing_unknowns(self):
        raw = legacy_structure()
        projected, issues = project_structure(raw)
        self.assertEqual(projected["total_score_source"], "structure")
        slots = projected["sections"][0]["slots"]
        self.assertEqual([slot["source_kind"] for slot in slots],
            ["listening_image_selection", "listening_multiple_choice"])
        unknown = [item for item in issues if item["code"] == "STRUCTURE_UNRESOLVED"]
        self.assertEqual(len(unknown), 9)
        self.assertTrue(all(item["blocking"] is False for item in unknown))

        mapped = apply_template_kind_mappings(projected, [{"section_id": "listen",
            "source_kind": "listening_image_selection", "target_kind": "single_choice",
            "teacher_confirmed": True}])
        self.assertEqual([slot["question_type"] for slot in mapped["sections"][0]["slots"]],
            ["single_choice", "single_choice"])
        self.assertEqual([slot["score_x100"] for slot in mapped["sections"][0]["slots"]], [100, 100])
        self.assertEqual(safe_template_structure(mapped)["sections"][0]["count"], 2)


if __name__ == "__main__": unittest.main()
