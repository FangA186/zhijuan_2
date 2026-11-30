"""Legacy independent scores stay out of generated question slots."""
import copy
import unittest

from services.exam.template_structure import safe_template_structure
from services.requirements.validation import apply_adjustments
from services.workbench.template_binding import project_structure
from services.workbench.workflow_sections import _sections


def question(qid, score):
    return {"id": qid, "number_label": qid, "kind": "short_answer", "score_x100": score,
            "source_pages": [1], "answer_space": {"lines": None, "height_mm": None}, "children": []}


def structure():
    sections = [{"id": f"s{index}", "title": f"第{index}部分", "score_x100": score,
                 "questions": [question(f"q{index}", score)]}
                for index, score in enumerate((2600, 3000, 4200), 1)]
    sections.append({"id": "quality", "title": "综合评价", "score_x100": 200, "questions": []})
    return {"schema_version": 1, "template_id": "legacy", "version": 1,
            "header": {"title": "旧模式卷", "total_score_x100": 10000, "duration_minutes": 60,
                       "student_fields": [], "source_region": None},
            "layout": {"paper_size": "A4", "columns": 1, "font_size_pt": 12},
            "sections": sections, "material_groups": [], "unresolved": []}


class LegacyIndependentScoringTests(unittest.TestCase):
    def test_empty_adjustments_preserve_score_without_creating_a_question(self):
        raw = structure()
        before = copy.deepcopy(raw)
        updated = apply_adjustments(raw, [], 10000)
        self.assertEqual(raw, before)
        self.assertEqual(updated["sections"][-1]["score_x100"], 200)
        self.assertEqual(updated["header"]["total_score_x100"], 10000)

        projected, issues = project_structure(updated)
        self.assertFalse([issue for issue in issues if issue["blocking"]])
        entity = projected["sections"][-1]
        self.assertEqual(entity["question_type"], "scoring_only")
        self.assertEqual((entity["count"], entity["slots"], entity["item_scores_x100"]), (0, [], []))
        safe = safe_template_structure(projected)
        self.assertEqual(safe["total_score_x100"], 10000)
        self.assertEqual(safe["sections"][-1]["total_score_x100"], 200)
        self.assertEqual((safe["sections"][-1]["count"], safe["sections"][-1]["slots"]), (0, []))

        generated_sections = _sections({"structure": safe}, ["书写"])
        self.assertEqual([row["id"] for row in generated_sections], ["s1", "s2", "s3"])
        self.assertEqual(sum(row["total_score_x100"] for row in generated_sections), 9800)

    def test_title_is_not_the_independent_scoring_discriminator(self):
        raw = structure()
        raw["sections"][-1]["title"] = "完全无关的公开标题"
        projected, _ = project_structure(raw)
        self.assertEqual(projected["sections"][-1]["question_type"], "scoring_only")

    def test_unclosed_or_unknown_empty_section_still_fails(self):
        for score, total in ((200, 9800), (0, 9800), (None, 9800)):
            with self.subTest(score=score, total=total):
                raw = structure()
                raw["sections"][-1].update(title="书写", score_x100=score)
                raw["header"]["total_score_x100"] = total
                with self.assertRaises(ValueError):
                    apply_adjustments(raw, [], total)

    def test_safe_structure_does_not_accept_arbitrary_zero_count_sections(self):
        projected, _ = project_structure(structure())
        projected["sections"][-1]["question_type"] = "short_answer"
        with self.assertRaises(ValueError):
            safe_template_structure(projected)


if __name__ == "__main__":
    unittest.main()
