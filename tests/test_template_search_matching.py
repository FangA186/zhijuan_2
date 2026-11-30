import unittest
from unittest.mock import patch

from services.curriculum.models import TextbookMaterial
from services.curriculum.search_context import curriculum_service
from services.template_search.matching import match_summary


def material(book_id, *, subject, grade, edition, volume, generation):
    return TextbookMaterial(id=book_id, title=book_id, dims={
        "zxxxd": {"id": "senior", "name": "高中"}, "zxxxk": {"id": subject, "name": subject},
        "zxxnj": {"id": grade, "name": grade}, "zxxbb": {"id": edition, "name": edition},
        "zxxcc": {"id": volume, "name": volume}, "zxxxjjc": {"name": generation}})


def catalog():
    return [material("a", subject="语文", grade="高一", edition="统编版", volume="必修上册", generation="新教材"),
        material("b", subject="物理", grade="高二", edition="沪教版", volume="选修上册", generation="旧教材"),
        material("c", subject="数学", grade="高三", edition="人教版", volume="必修下册", generation="新教材")]


def context():
    return {"subject": "语文", "grade": "高一", "textbook_grade": "高一", "grade_match": "exact",
        "edition": "统编版", "volume": "必修上册", "textbook_generation": "新教材", "match_warnings": []}


class TemplateMatchEvidenceTests(unittest.TestCase):
    def run_match(self, header):
        with patch.object(curriculum_service.repo, "get_all_materials", return_value=catalog()):
            return match_summary(context(), "review", None,
                {"province_code": "310000", "city_code": "310100"}, header, "")

    def test_explicit_catalog_conflicts_are_mismatches(self):
        result = self.run_match("上海市高二物理模拟试卷\n沪教版 选修上册 旧教材")
        self.assertEqual(set(result["mismatched"]), {
            "subject", "textbook_grade", "edition", "volume", "textbook_generation"})
        self.assertIn("原卷:物理", result["evidence"]["subject"])

    def test_absent_labels_stay_unknown_and_body_text_is_not_evidence(self):
        header = "\n".join(["某校参考卷"] * 12 + ["语文 高二 沪教版 选修上册 旧教材"])
        result = self.run_match(header)
        self.assertTrue(set(context()).intersection(result["unknown"]))
        self.assertEqual(result["mismatched"], [])

    def test_ambiguous_header_labels_do_not_claim_exact_match(self):
        result = self.run_match("高一高二联考\n语文与数学联合试题")
        self.assertIn("subject", result["unknown"])
        self.assertNotIn("subject", result["matched"])
        self.assertIn("textbook_grade", result["unknown"])


if __name__ == "__main__":
    unittest.main()
