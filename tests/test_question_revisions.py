"""Offline revision-token and frozen-candidate validation checks."""
import copy
import json
from pathlib import Path
import unittest

from services.exam.question_revisions import (
    QuestionRevisionError, edit_revision_token, invalidated_validation, parse_edit_revision, validate_edit,
)


def single_candidate():
    candidate = json.loads((Path(__file__).resolve().parents[1] / "examples/candidate.json").read_text())
    candidate["public"]["local_id"] = "q01"
    candidate["private"]["answers"][0]["local_question_id"] = "q01"
    return candidate


def material_candidate():
    group_id = "mg_sec_read_1"
    children, answers, frozen = [], [], []
    for order in (1, 2):
        local_id, template_slot = f"q01.{order}", f"leaf_{order}"
        child = {"local_id": local_id, "kind": "short_answer", "prompt": [{"type": "text", "text": "题目"}],
            "options": [], "score_x100": 100, "material_ids": [group_id], "children": [],
            "answer_space_lines": 2, "order": order, "template_slot_id": template_slot,
            "material_group_id": group_id}
        children.append(child)
        answers.append({"local_question_id": local_id, "answer_kind": "free_text", "correct_option_ids": [],
            "accepted_answers": [{"value": "答案", "format": "text", "conditions": ""}],
            "solution": [{"type": "text", "text": "说明"}],
            "rubric": [{"id": f"r{order}", "description": "正确", "score_x100": 100,
                        "acceptable_variants": []}]})
        frozen.append({"kind": "short_answer", "score_x100": 100, "order": order,
            "template_slot_id": template_slot, "material_group_id": group_id})
    public = {"local_id": "q01", "kind": "material_group", "prompt": [{"type": "text", "text": "材料"}],
        "options": [], "score_x100": 0, "material_ids": [group_id], "children": children,
        "answer_space_lines": 0, "section_id": "sec_read", "section_title": "阅读", "section_order": 1,
        "order": 1, "template_slot_id": "slot_1", "material_group_id": group_id}
    slot = {"slot_id": "slot_q01", "kind": "material_group", "score_x100": 200,
        "material_id": group_id, "material_group_id": group_id, "section_id": "sec_read",
        "section_title": "阅读", "section_order": 1, "order": 1, "template_slot_id": "slot_1",
        "child_slots": frozen}
    return {"public": public, "private": {"answers": answers}}, slot


class QuestionRevisionTests(unittest.TestCase):
    def test_token_binds_job_slot_revision_and_content(self):
        candidate = single_candidate()
        base = edit_revision_token("job_a", "slot_q01", 1, candidate)
        changed = copy.deepcopy(candidate)
        changed["public"]["prompt"][0]["text"] += "修改"
        self.assertEqual(len(base), 64)
        self.assertNotEqual(base, edit_revision_token("job_b", "slot_q01", 1, candidate))
        self.assertNotEqual(base, edit_revision_token("job_a", "slot_q02", 1, candidate))
        self.assertNotEqual(base, edit_revision_token("job_a", "slot_q01", 2, candidate))
        self.assertNotEqual(base, edit_revision_token("job_a", "slot_q01", 1, changed))

    def test_if_match_requires_the_opaque_string_token(self):
        token = "a" * 64
        self.assertEqual(parse_edit_revision(f'"{token}"'), token)
        for value, status in ((None, 428), ('"stale"', 422), ('W/"' + token + '"', 422)):
            with self.subTest(value=value), self.assertRaises(QuestionRevisionError) as caught:
                parse_edit_revision(value)
            self.assertEqual(caught.exception.status_code, status)

    def test_content_only_material_edit_passes_but_frozen_child_score_change_is_rejected(self):
        candidate, slot = material_candidate()
        candidate["public"]["prompt"][0]["text"] = "教师替换的材料"
        validate_edit(candidate, slot, {"subject": "语文"}, "job:slot:edit:2")
        candidate["public"]["children"][0]["score_x100"] = 150
        with self.assertRaises(QuestionRevisionError) as caught:
            validate_edit(candidate, slot, {"subject": "语文"}, "job:slot:edit:2")
        self.assertEqual(caught.exception.status_code, 422)

    def test_wrong_type_or_score_cannot_be_saved_against_slot(self):
        candidate = single_candidate()
        slot = {"slot_id": "slot_q01", "kind": "single_choice", "score_x100": 300}
        validate_edit(candidate, slot, {"subject": "math"}, "job:slot:edit:2")
        with self.assertRaises(QuestionRevisionError):
            validate_edit(candidate, {**slot, "kind": "fill_blank"}, {"subject": "math"}, "job:slot:edit:2")
        candidate["public"]["score_x100"] = 200
        with self.assertRaises(QuestionRevisionError):
            validate_edit(candidate, slot, {"subject": "math"}, "job:slot:edit:2")

    def test_invalidation_is_review_and_binds_new_question_revision(self):
        result = invalidated_validation("q01", "job:slot:edit:2", 4, 5, single_candidate())
        self.assertEqual(result["overall_status"], "REVIEW")
        self.assertEqual(result["revision"]["question_revision_id"], "job:slot:edit:2")
        self.assertEqual(result["rule_checks"][0]["status"], "REVIEW")
        self.assertEqual(len(result["evidence_hash"]), 64)

    def test_edit_rechecks_new_revision_without_reusing_old_model_evidence(self):
        candidate = single_candidate()
        slot = {"slot_id": "slot_q01", "kind": "single_choice", "score_x100": 300,
                "spec_revision": 4, "plan_revision": 5}
        report = validate_edit(candidate, slot, {"subject": "math"}, "job:slot:edit:2")
        self.assertEqual(report["revision"]["question_revision_id"], "job:slot:edit:2")
        self.assertEqual(report["overall_status"], "REVIEW")
        self.assertIsNone(report["blind_evidence"])
        self.assertNotIn("reviewer_report", report)
        checks = {check["rule_id"]: check for check in report["rule_checks"]}
        self.assertEqual(checks["STRUCTURE"]["status"], "PASS")
        self.assertEqual(checks["BLIND_COMPARISON"]["status"], "REVIEW")
        self.assertNotIn("CONTENT_REVISION_CHANGED", checks)


if __name__ == "__main__":
    unittest.main()
