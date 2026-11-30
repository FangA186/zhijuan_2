"""Offline English snapshot -> spec -> plan -> author/reviewer/validator trace."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.api.store import ExamStore
from services.blueprint.generator import BlueprintGenerator
from services.blueprint.planner import planning_input
from services.blueprint.template_slots import build_template_slots
from services.curriculum import curriculum_service
from services.exam.english_constraints import build_english_constraints
from services.exam.question_review import review_candidate
from services.exam.spec_service import SpecService
from services.exam.spec_validation import validate_spec
from services.exam.generation_context import author_input
from services.validators import validate_candidate
from tests.test_english_constraints import Repo, spec as source_spec

ROOT = Path(__file__).resolve().parents[1]


def exam_spec():
    value = json.loads((ROOT / "examples/exam-spec-primary.json").read_text(encoding="utf-8"))
    value.update(stage="junior", stage_year=1, grade_label="七年级", subject_code="english",
        subject_label="英语", textbook="初中英语七年级上册", module="七年级上册", material_id="book-en")
    value["taught_scope"]["topics"] = []
    for section in value["sections"]:
        section["topics"] = []
    return value


def sample_candidate():
    question = {"local_id": "q1", "kind": "single_choice", "prompt": [{"type": "text", "text": "1+1?"}],
        "options": [{"id": key, "content": [{"type": "text", "text": key}]} for key in ("A", "B")],
        "score_x100": 200, "material_ids": [], "children": [], "answer_space_lines": 0}
    answer = {"local_question_id": "q1", "answer_kind": "selection", "correct_option_ids": ["B"],
        "accepted_answers": [], "solution": [{"type": "text", "text": "2"}],
        "rubric": [{"id": "r1", "description": "correct", "score_x100": 200, "acceptable_variants": []}]}
    return {"public": question, "private": {"answers": [answer]}}


class CaptureReviewer:
    def __init__(self, spec, slot):
        self.spec, self.slot, self.same_paper_questions = spec, slot, []

    def run(self, role, payload, schema):
        self.payload = payload
        return {"question_revision_id": self.slot["question_revision_id"], "action": "manual_review",
                "issues": [], "summary": "英语词汇范围需要人工复核"}


class EnglishGenerationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Repo(Path(self.temp.name) / "official")
        self.repo.vocab_images_base.mkdir(parents=True, exist_ok=True)
        self.repo._vocab_by_material_id["book-en"]["images"][0].update(
            rel_path="book-en/page-1.png", url="/v1/curriculum/materials/book-en/vocab/images/page-1.png")
        self.repo_patch = patch.object(curriculum_service, "repo", self.repo)
        self.repo_patch.start()
        self.config = {"passage_themes": ["校园生活"], "theme_prompt": "Use a school-life passage."}
        with patch("services.exam.english_constraints.run_ocr", return_value="Word List\napple n. 苹果\nbook n. 书"):
            self.snapshot = build_english_constraints(source_spec(), self.config)
        self.spec = exam_spec()
        self.spec["english_constraints"] = self.snapshot

    def tearDown(self):
        self.repo_patch.stop()
        self.temp.cleanup()

    def test_spec_service_drops_forged_snapshot_and_revision_tracks_config(self):
        local = ExamStore()
        incoming = {**self.spec, "english_config": self.config,
                    "english_constraints": {"textbook_id": "client-forged", "constraints_hash": "0" * 64}}
        with patch("services.exam.spec_service.store", local):
            saved = SpecService.update_spec(incoming)
            trusted = local.get_canonical_spec()
            self.assertNotIn("english_constraints", trusted)
            self.assertNotIn("english_config", trusted)
            self.assertEqual(saved["english_config"], self.config)
            first_revision = local.get_spec_revision()
            changed = copy.deepcopy(saved)
            changed["english_config"]["theme_prompt"] = "Use a different teacher-selected theme."
            SpecService.update_spec(changed, expected_revision=first_revision)
            self.assertGreater(local.get_spec_revision(), first_revision)

    def test_without_vocabulary_snapshot_scope_is_reviewed_and_plan_uses_bounded_fallback(self):
        validate_spec(self.spec, require_scope_confirmation=True)
        missing = copy.deepcopy(self.spec)
        missing.pop("english_constraints")
        validate_spec(missing, require_scope_confirmation=True)  # 词表页关闭后允许无约束
        from services.exam.english_constraints import english_scope_check
        status, reason = english_scope_check(missing)
        self.assertEqual(status, "REVIEW")
        self.assertIn("未限定教材词表", reason)
        plan = BlueprintGenerator.generate(missing)
        self.assertTrue(plan["slots"])
        slot = plan["slots"][0]
        self.assertEqual(slot["knowledge_ids"], ["英语词汇范围"])
        self.assertTrue(any("未限定教材词表" in item for item in slot["constraints"]))
        teacher_input = planning_input(missing, plan)
        self.assertNotIn("english_constraints", teacher_input["spec"])
        self.assertEqual(teacher_input["slots"][0]["allowed_knowledge_ids"], ["英语词汇范围"])

    def test_template_empty_chapter_uses_same_frozen_english_scope(self):
        spec = copy.deepcopy(self.spec)
        spec["sections"] = [{"id": "read", "title": "阅读理解", "question_type": "short_answer",
            "count": 2, "score_each_x100": 100, "topics": []}]
        structure = {"sections": [{"section_id": "read", "order": 1, "title": "阅读理解",
            "question_type": "short_answer", "count": 2, "total_score_x100": 200,
            "item_scores_x100": [100, 100], "material_groups": [], "slots": [
                {"template_slot_id": "read:q1", "order": 1, "kind": "short_answer", "score_x100": 100},
                {"template_slot_id": "read:q2", "order": 2, "kind": "short_answer", "score_x100": 100}]}]}
        slots = build_template_slots(spec, structure)
        self.assertEqual([item["target_topic"] for item in slots], ["英语词汇范围"] * 2)
        self.assertTrue(all("OCR词表只是范围线索" in item["constraints"][0] for item in slots))

    def test_author_and_reviewer_receive_snapshot_and_review_guidance(self):
        slot = BlueprintGenerator.generate(self.spec)["slots"][0]
        author = author_input(self.spec, slot, "en-1")
        self.assertEqual(author["spec"]["english_constraints"]["constraints_hash"], self.snapshot["constraints_hash"])
        self.assertTrue(any("必须人工复核" in value for value in author["slot"]["constraints"]))
        slot["question_revision_id"] = "en-rev-1"
        reviewer = CaptureReviewer(self.spec, slot)
        result = review_candidate(reviewer, {}, {}, None)
        self.assertEqual(result["action"], "manual_review")
        self.assertEqual(reviewer.payload["spec"]["english_constraints"], self.snapshot)
        self.assertTrue(any("必须人工复核" in value for value in reviewer.payload["slot"]["constraints"]))

    def test_candidate_scope_check_stays_review_and_invalid_snapshot_fails(self):
        candidate = sample_candidate()
        slot = {"slot_id": "en-1", "kind": "single_choice", "score_x100": 200}
        result = validate_candidate(candidate, slot, self.spec)
        check = next(item for item in result["rule_checks"] if item["check_code"] == "ENGLISH_VOCAB_SCOPE")
        self.assertEqual(check["status"], "REVIEW")
        self.assertTrue(check["manual_allowed"])
        self.assertEqual(result["checker_version"], "15")
        broken = copy.deepcopy(self.spec)
        broken["english_constraints"]["constraints_hash"] = "0" * 64
        failed = validate_candidate(candidate, slot, broken)
        self.assertEqual(next(item["status"] for item in failed["rule_checks"]
                              if item["check_code"] == "ENGLISH_VOCAB_SCOPE"), "FAIL")


if __name__ == "__main__":
    unittest.main()
