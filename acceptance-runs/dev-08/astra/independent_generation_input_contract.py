"""Isolated role-input checks after the first real generation failed."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys

os.environ["ZHIJUAN_SKIP_DOTENV"] = "1"
os.environ["DATABASE_URL"] = ""
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from jsonschema import Draft202012Validator
from independent_generation_checks import base
from services.blueprint.planner import planning_input
from services.exam.generation_context import author_input
from services.exam.question_review import review_candidate

OUT = Path(__file__).resolve().parent / "generation-input-contract-astra-r2.json"
assert not OUT.exists()
spec, template, plan, slot, candidate = base()
poetry = author_input(spec, slot, "independent-poetry")
modern_slot = copy.deepcopy(slot)
modern_slot["chinese_binding"] = {"kind": "modern", "theme_prompt": "以校园环保为主题"}
modern = author_input(spec, modern_slot, "independent-modern")
slot["question_revision_id"] = "independent-contract-revision"
class Capture:
    def __init__(self):
        self.spec, self.slot = spec, slot
    def run(self, role, payload, schema):
        self.payload = payload
        return {"question_revision_id": slot["question_revision_id"], "action": "manual_review",
                "issues": [], "summary": "Synthetic transport capture only; no real model output."}
capture = Capture()
review_candidate(capture, candidate, {}, None)
payload = capture.payload
poetry_instruction = poetry["output_skeleton"]["public"]["prompt"][0]["text"]
modern_instruction = modern["output_skeleton"]["public"]["prompt"][0]["text"]
illegal = copy.deepcopy(candidate)
illegal["private"]["answers"][0]["solution_note"] = "Synthetic forbidden extra field"
errors = list(Draft202012Validator(payload["candidate_schema"]).iter_errors(illegal))
planner = planning_input(spec, plan)
author_skill = (ROOT / "skills/question-author/SKILL.md").read_text()
checks = {
    "poetry_requires_real_selected_work": "真实古诗文原文" in poetry_instruction and "不得仿写" in poetry_instruction,
    "poetry_skeleton_no_contradictory_original_material_instruction": "全新共享材料" not in poetry_instruction,
    "modern_material_still_requires_original": "全新共享材料" in modern_instruction and "不能复用参考卷原文" in modern_instruction,
    "reviewer_has_separate_candidate_schema": set(payload["candidate_schema"]["required"]) == {"public", "private"},
    "review_output_schema_unchanged": "action" in payload["output_schema"]["required"] and "public" not in payload["output_schema"]["properties"],
    "illegal_solution_note_still_rejected": any(e.validator == "additionalProperties" and list(e.path) == ["private", "answers", 0] for e in errors),
    "all_role_inputs_explain_score_units": all("100=1分" in text for text in
        (poetry["score_unit"], payload["score_unit"], planner["counting_policy"]["score_unit"])),
    "writing_qualifiers_remain_hard_requirements": "不把“约600字”改成“不少于600字”" in author_skill,
}
files = ("services/exam/generation_context.py", "services/exam/question_review.py", "services/blueprint/planner.py",
         "skills/question-author/SKILL.md", "skills/question-reviewer/SKILL.md", "skills/exam-planner/SKILL.md")
result = {"executor": "GPT-6-Astra", "status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
    "model_calls": 0, "live_state_mutations": False, "reviewer_transport_mocked": True,
    "source_files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files},
    "limitation": "Proves the production input contract was corrected, not that a new model output follows it. Existing failed candidates are untouched."}
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({key: result[key] for key in ("status", "checks")}, ensure_ascii=False))
