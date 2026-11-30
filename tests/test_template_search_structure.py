from pathlib import Path
import unittest
from copy import deepcopy

from services.regions import DATA_VERSION
from services.template_search.confirmations import TemplateConfirmations, TemplateUnconfirmable
from services.template_search.storage import validate_files
from services.template_search.structure import parse_structure

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class TemplateQuestionBodyCoverageTests(unittest.TestCase):
    def test_old_uploaded_structure_without_correction_metadata_can_be_confirmed(self):
        region = {"province_code": "310000", "city_code": "310100", "data_version": DATA_VERSION}
        snapshot = {"template_id": "legacy-upload", "template_version": 2, "structure_version": 2,
            "source_kind": "upload", "target_region": region, "source_region": None,
            "complete": True, "completeness_evidence": {"source_complete": True, "manual_check_required": True},
            "review_items": [], "structure": {"sections": [{"section_id": "s1"}], "total_score_x100": 100},
            "curriculum": {"textbook_id": "synthetic"}, "purpose": "practice"}
        saved = []

        class Repository:
            def get_template(self, template_id, version=None):
                return deepcopy(snapshot)

            def create_confirmation(self, confirmation, *, exam_id):
                saved.append((confirmation, exam_id))

        payload = {"template_version": 2, "structure_version": 2, "target_region": region,
            "source_completeness_acknowledged": True}
        selection = TemplateConfirmations(Repository()).confirm("legacy-upload", payload, exam_id="session1")
        self.assertEqual(selection["corrections_version"], 0)
        self.assertEqual(saved[0][1], "session1")
        self.assertNotIn("corrections_version", snapshot)
        snapshot["corrections_version"] = 7
        self.assertEqual(TemplateConfirmations(Repository()).confirm(
            "legacy-upload", payload, exam_id="session1")["corrections_version"], 7)

    def _parse(self, name):
        data = (FIXTURES / name).read_bytes()
        files = validate_files([(name, data)])
        return parse_structure(files)

    def test_summary_only_pdf_is_not_a_complete_template(self):
        result = self._parse("dev08-astra-summary-only-synthetic.pdf")
        self.assertFalse(result["complete"])
        self.assertFalse(result["completeness_evidence"]["question_body_complete"])
        self.assertIn("QUESTION_BODY_MISSING", {item["code"] for item in result["review_items"]})
        coverage = result["completeness_evidence"]["question_coverage"][0]
        self.assertEqual(coverage["observed_question_numbers"], [])
        self.assertEqual(coverage["coverage_basis"], "unverified")
        self.assertFalse(coverage["verified"])

    def test_question_stems_cover_the_declared_numbered_slots(self):
        result = self._parse("dev08-astra-complete-synthetic.pdf")
        self.assertTrue(result["complete"])
        self.assertTrue(result["completeness_evidence"]["question_body_complete"])
        self.assertEqual(result["completeness_evidence"]["question_body_coverage"][0]["observed_numbered_bodies"], 2)

    def test_summary_only_cannot_be_marked_complete_by_page_acknowledgement(self):
        result = self._parse("dev08-astra-summary-only-synthetic.pdf")
        self.assertTrue(result["completeness_evidence"]["source_complete"])
        self.assertFalse(result["complete"])
        self.assertTrue(next(item for item in result["review_items"]
                             if item["code"] == "QUESTION_BODY_MISSING")["blocking"])

    def test_teacher_ack_and_score_correction_cannot_complete_missing_bodies(self):
        parsed = self._parse("dev08-astra-summary-only-synthetic.pdf")
        region = {"province_code": "310000", "city_code": "310100", "data_version": DATA_VERSION}

        class Repository:
            def get_template(self, template_id, version=None):
                return deepcopy(snapshot)

            def create_confirmation(self, confirmation):
                raise AssertionError("incomplete template must not be confirmed")

            def save_version(self, template_id, version):
                raise AssertionError("incomplete template must not be corrected into complete")

        snapshot = {"template_id": "summary-only", "template_version": 1, "structure_version": 1,
            "source_kind": "upload", "target_region": region, "source_region": None,
            "complete": parsed["complete"], "completeness_evidence": parsed["completeness_evidence"],
            "review_items": parsed["review_items"], "structure": parsed["structure"]}
        payload = {"template_version": 1, "structure_version": 1, "target_region": region,
            "source_completeness_acknowledged": True,
            "corrections": {"structure": {"title": "corrected", "total_score_x100": 1000,
                "duration_minutes": 20, "sections": [{"section_id": "sec_1", "title": "选择题",
                    "count": 2, "item_scores_x100": [500, 500]}]}}}
        with self.assertRaises(TemplateUnconfirmable):
            TemplateConfirmations(Repository()).confirm("summary-only", payload)


if __name__ == "__main__":
    unittest.main()
