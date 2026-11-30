"""Offline DEV-08 vertical path: planner slot -> author -> public blind input -> checks."""
import copy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from reference_code.adapter_contract import RunResult
from services.blueprint.generator import BlueprintGenerator
from services.blueprint.planner import bind_design, planning_input
from services.exam.generation_context import author_input
from services.exam.question_service import QuestionService
from services.exam.template_generation import generation_template
from services.exam.template_structure import safe_template_structure
from services.validators import validate_candidate

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class OfflineAdapter:
    def __init__(self):
        self.requests = []

    def run_stage(self, request, emit, cancelled):
        self.requests.append(request)
        if cancelled():
            return RunResult("CANCELLED", None, (), {}, "CANCELLED")
        payload = request.input_payload
        if request.role == "author":
            candidate = copy.deepcopy(payload["output_skeleton"])
            if candidate["public"]["kind"] == "material_group":
                group_no = candidate["public"]["material_group_id"].rsplit("_", 1)[-1]
                candidate["public"]["prompt"] = [{"type": "text", "text": f"阅读材料{group_no}：苏轼夜游赤壁，江面月光清澈。"}]
                candidate["public"]["children"][0]["prompt"] = [{"type": "text", "text": f"结合《赤壁赋》材料{group_no}，概括作者情感变化。"}]
                candidate["public"]["children"][1]["prompt"] = [{"type": "text", "text": f"材料{group_no}描写的江面月光有什么特点？"}]
                values = ["由乐转悲再转喜", "清澈明亮"]
            else:
                writing = payload["slot"]["chinese_binding"]["writing_prompt"]
                candidate["public"]["prompt"] = [{"type": "text", "text": f"{writing} 请结合生活细节展开。"}]
                values = ["作文任务符合记叙成长经历"]
            for answer, value in zip(candidate["private"]["answers"], values, strict=True):
                answer["accepted_answers"] = [{"value": value, "format": "text", "conditions": "符合题意"}]
            return RunResult("SUCCEEDED", candidate, (), {"total_tokens": 0}, None)
        if request.role == "solver":
            public = payload["public_question"]
            if public["kind"] == "material_group":
                answers = [{"local_question_id": child["local_id"], "derived_answer": value,
                            "selected_option_ids": []} for child, value in zip(
                                public["children"], ["由乐转悲再转喜", "清澈明亮"], strict=True)]
                derived = json.dumps({"answers": answers}, ensure_ascii=False)
            else:
                derived = "作文任务符合记叙成长经历"
            return RunResult("SUCCEEDED", {"derived_answer": derived, "selected_option_ids": [], "steps": []},
                             (), {"total_tokens": 0}, None)
        return RunResult("SUCCEEDED", {"question_revision_id": payload["question_revision_id"],
            "action": "no_change", "issues": [], "summary": "离线复核输入中的冻结绑定。"},
            (), {"total_tokens": 0}, None)


class Dev08GenerationTests(unittest.TestCase):
    def setUp(self):
        self.spec = fixture("dev08-chinese-spec.json")
        self.template = fixture("dev08-template-snapshot.json")
        self.template["structure"] = safe_template_structure(self.template["structure"])
        self.reference_text = (FIXTURES / "dev08-reference-text.txt").read_text(encoding="utf-8").splitlines()
        self.skeleton = BlueprintGenerator.generate(self.spec, spec_revision=4, revision=2,
                                                    template_context=self.template)
        design = {"summary": "按已确认参考结构组成离线蓝图，不代表真实模型输出。", "conflicts": [], "slots": []}
        for slot in self.skeleton["slots"]:
            design["slots"].append({"slot_id": slot["slot_id"], "knowledge_ids": slot["knowledge_ids"],
                "cognitive_target": "阅读分析与清晰表达", "difficulty": "medium",
                "design_brief": f"围绕{slot['section_title']}第{slot['order']}题组设计可核验的原创任务。", "rationale": "遵循教师范围与结构"})
        self.plan = bind_design(self.skeleton, design, {"run_id": "offline-fixture"})

    def test_chinese_material_and_essay_are_frozen_and_blind_public_only(self):
        self.assertEqual(sum(slot["score_x100"] for slot in self.plan["slots"]), 1600)
        group = next(slot for slot in self.plan["slots"] if slot["kind"] == "material_group")
        essay = next(slot for slot in self.plan["slots"] if slot["kind"] == "essay")
        groups = [slot for slot in self.plan["slots"] if slot["kind"] == "material_group"]
        self.assertEqual([sum(child["score_x100"] for child in slot["child_slots"]) for slot in groups], [300, 300])
        self.assertEqual(len(groups[0]["child_slots"]), 2)
        self.assertEqual(len(groups[1]["child_slots"]), 2)
        self.assertEqual([child["order"] for group_slot in groups for child in group_slot["child_slots"]], [1, 2, 3, 4])
        self.assertEqual(essay["order"], 5)
        self.assertEqual([slot["section_id"] for slot in groups], ["sec_read", "sec_read"])
        self.assertEqual(len({slot["material_group_id"] for slot in groups}), 2)
        self.assertEqual(groups[0]["chinese_binding"]["allowed_works"], ["《赤壁赋》"])
        self.assertEqual(essay["chinese_binding"]["writing_prompt"], self.spec["chinese_config"]["writing_prompt"])

        plan_input = planning_input(self.spec, self.skeleton)
        self.assertEqual(plan_input["slots"][0]["child_slots"][0]["kind"], "short_answer")
        self.assertEqual(plan_input["template_policy"]["curriculum_match"]["grade_match"], "exact")
        self.assertNotIn("劝学", json.dumps(plan_input, ensure_ascii=False))
        group_payload = author_input(self.spec, group, "q01")
        self.assertIn('真实古诗文原文', group_payload['output_skeleton']['public']['prompt'][0]['text'])
        modern_slot = copy.deepcopy(group)
        modern_slot['chinese_binding'] = {'kind': 'modern'}
        modern_payload = author_input(self.spec, modern_slot, 'modern')
        self.assertIn('全新共享材料', modern_payload['output_skeleton']['public']['prompt'][0]['text'])
        essay_payload = author_input(self.spec, essay, "q02")
        self.assertIn("《赤壁赋》", json.dumps(group_payload, ensure_ascii=False))
        self.assertEqual(group_payload["slot"]["template_curriculum_match"]["grade_match"], "exact")
        self.assertIn(self.spec["chinese_config"]["writing_prompt"], json.dumps(essay_payload, ensure_ascii=False))
        self.assertNotIn("劝学", json.dumps(group_payload, ensure_ascii=False))

        adapter = OfflineAdapter()
        with patch("services.exam.question_generation.reference_text_for_originality", return_value=self.reference_text), \
             patch.object(QuestionService, "get_adapter", return_value=adapter):
            results = [QuestionService.generate_slot_result(f"q{slot['order']:02d}", spec=self.spec,
                slot={**slot, "template_snapshot": self.plan["template_snapshot"]})
                for slot in groups]
            essay_result = QuestionService.generate_slot_result(f"q{essay['order']:02d}", spec=self.spec,
                slot={**essay, "template_snapshot": self.plan["template_snapshot"]})
        candidate = results[0]["candidate"]
        self.assertEqual(candidate["public"]["kind"], "material_group")
        self.assertEqual(candidate["public"]["score_x100"], 0)
        for result in results:
            checks = {check["check_code"]: check["status"] for check in result["validation"]["rule_checks"]}
            self.assertEqual(checks["SLOT"], "PASS")
            self.assertEqual(checks["TEMPLATE_CURRICULUM_MATCH"], "PASS")
            self.assertEqual(checks["SHARED_MATERIAL_BINDING"], "PASS")
            self.assertEqual(checks["CHINESE_POETRY_BINDING"], "PASS")
            self.assertEqual(checks["CHINESE_POETRY_CONTENT"], "PASS")
        selected = validate_candidate(candidate, groups[0], self.spec,
                                      reference_text=["本卷选自《赤壁赋》"])
        selected_check = next(check for check in selected["rule_checks"]
                              if check["check_code"] == "CHINESE_POETRY_CONTENT")
        self.assertEqual(selected_check["status"], "PASS")
        copied = copy.deepcopy(candidate)
        copied["public"]["children"][0]["prompt"] = [{"type": "text", "text": "结合《劝学》概括论证方法。"}]
        copied_check = validate_candidate(copied, groups[0], self.spec,
                                          reference_text=self.reference_text)
        poetry_check = next(check for check in copied_check["rule_checks"]
                            if check["check_code"] == "CHINESE_POETRY_CONTENT")
        self.assertEqual(poetry_check["status"], "FAIL")
        unverified = copy.deepcopy(groups[0])
        unverified["template_curriculum_match"] = {"grade_match": "teacher_selected_unverified",
            "textbook_generation": None, "match_warnings": ["年级待核对"],
            "source_match": {"mismatched": ["school_year"], "unknown": [], "warnings": []}}
        unverified_check = validate_candidate(candidate, unverified, self.spec, reference_text=self.reference_text)
        match_check = next(check for check in unverified_check["rule_checks"]
                           if check["check_code"] == "TEMPLATE_CURRICULUM_MATCH")
        self.assertEqual(match_check["status"], "REVIEW")
        self.assertIn("school_year", match_check["evidence_summary"])
        essay_checks = {check["check_code"]: check["status"] for check in essay_result["validation"]["rule_checks"]}
        self.assertEqual(essay_checks["CHINESE_ESSAY_BINDING"], "PASS")
        self.assertEqual(essay_checks["CHINESE_ESSAY_CONTENT"], "PASS")
        edited = copy.deepcopy(candidate)
        edited["public"]["prompt"][0]["text"] += "（教师修改材料）"
        from services.api.store import ExamStore
        with patch.dict(os.environ, {"DATABASE_URL": ""}):
            local = ExamStore()
            local.candidates = [candidate]
            local.candidate_spec_revision = local.spec_revision
            local.candidate_plan_revision = local.blueprint["revision"]
            local.validation = {candidate["public"]["local_id"]: {"overall_status": "PASS", "rule_checks": []}}
            local.update_candidate(edited)
        self.assertEqual(local.validation[candidate["public"]["local_id"]]["overall_status"], "REVIEW")
        self.assertEqual(local.validation[candidate["public"]["local_id"]]["rule_checks"][-1]["rule_id"], "RULE_CONTENT_CHANGED")
        self.assertNotEqual(candidate["public"]["prompt"][0]["text"], edited["public"]["prompt"][0]["text"])
        solver_input = next(request.input_payload for request in adapter.requests if request.role == "solver")
        self.assertEqual(set(solver_input), {"public_question"})
        self.assertNotIn("劝学", json.dumps(solver_input, ensure_ascii=False))
        self.assertNotIn("private", json.dumps(solver_input, ensure_ascii=False))
        essay_review = next(request.input_payload for request in adapter.requests
                            if request.role == "reviewer" and request.input_payload["slot"]["section_id"] == "sec_essay")
        self.assertEqual(essay_review["slot"]["chinese_binding"]["writing_prompt"],
                         self.spec["chinese_config"]["writing_prompt"])
        self.assertEqual(essay_review["spec"]["chinese_config"], self.spec["chinese_config"])
        self.assertNotIn("private", candidate["public"])

    def test_legacy_region_can_be_read_but_cannot_start_planning(self):
        old = copy.deepcopy(self.spec)
        old["region"] = "用户自报地区"
        old.pop("confirmed_template")
        with self.assertRaisesRegex(ValueError, "REFERENCE_UPLOAD_REQUIRED"):
            generation_template(old)

    def test_poetry_quote_is_review_but_copied_question_fails(self):
        from services.validators.originality import check_originality
        slot = {"chinese_binding": {"kind": "poetry", "allowed_works": ["《劝学》"]}}
        excerpt = "故不积跬步，无以至千里。吾尝终日而思矣，不如须臾之所学也。"
        quote = {"prompt": [{"type": "text", "text": excerpt}], "options": [], "children": []}
        quoted = check_originality(quote, [excerpt], slot)
        self.assertEqual((quoted[0], quoted[2]), ("REVIEW", "POETRY_QUOTE"))
        copied = {"prompt": [{"type": "text", "text": "结合《劝学》中的“不积跬步，无以至千里”，分析作者如何论证学习的重要性，并说明理由。"}],
                  "options": [], "children": []}
        duplicate = check_originality(copied, [copied["prompt"][0]["text"]], slot)
        self.assertEqual((duplicate[0], duplicate[2]), ("FAIL", "REFERENCE_DUPLICATE"))

if __name__ == "__main__":
    unittest.main()
