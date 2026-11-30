"""Independent planner-input / binding contract checks, without live calls."""
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.blueprint.generator import BlueprintGenerator
from services.blueprint.planner import allowed_knowledge_ids, bind_design, planning_input
from services.exam.template_structure import safe_template_structure

OUT = Path(__file__).resolve().parent / (sys.argv[1] if len(sys.argv) > 1 else "planning-input-allowed-topics-astra-r2.json")
assert not OUT.exists()
spec = json.loads((ROOT / "tests/fixtures/dev08-chinese-spec.json").read_text())
spec["chinese_config"]["poetry_list"] = ["《赤壁赋》苏轼"]
template = json.loads((ROOT / "tests/fixtures/dev08-template-snapshot.json").read_text())
template["structure"] = safe_template_structure(template["structure"])
skeleton = BlueprintGenerator.generate(spec, template_context=template)
payload = planning_input(spec, skeleton)
checks, rows = [], []
counting = payload["counting_policy"]
checks.append({"id": "explicit-three-root-five-leaf-counting", "status": "PASS" if
    counting["top_level_slot_count"] == len(skeleton["slots"]) == 3 and counting["leaf_question_count"] == 5
    and counting["difficulty_quotas_unit"] == "top_level_slot_count"
    and counting["spec_difficulty_distribution_unit"] == "percentage" else "FAIL"})
for source, shown in zip(skeleton["slots"], payload["slots"], strict=True):
    allowed = sorted(allowed_knowledge_ids(spec, source))
    rows.append({"slot_id": source["slot_id"], "allowed_knowledge_ids": shown["allowed_knowledge_ids"]})
    checks.append({"id": f"planner-input-{source['slot_id']}", "status": "PASS" if shown["allowed_knowledge_ids"] == allowed and allowed else "FAIL"})
design = {"summary": "独立合成规划，仅用于验证允许集合传递与合同校验。", "conflicts": [], "slots": [
    {"slot_id": slot["slot_id"], "knowledge_ids": sorted(allowed_knowledge_ids(spec, slot)),
     "difficulty": slot["estimated_difficulty"], "cognitive_target": "理解并分析指定材料",
     "design_brief": f"合成独立设计 {index}，保持教师的篇目和结构约束。", "rationale": "覆盖指定教师范围。"}
    for index, slot in enumerate(skeleton["slots"], 1)]}
bound = bind_design(skeleton, design, {"executor": "offline synthetic fixture"})
checks.append({"id": "visible-allowed-ids-bind-successfully", "status": "PASS" if len(bound["slots"]) == len(skeleton["slots"]) else "FAIL"})
tampered = copy.deepcopy(design)
tampered["slots"][0]["knowledge_ids"] = ["古诗文篇目：《劝学》荀子"]
try:
    bind_design(skeleton, tampered, {})
    rejected = False
except ValueError:
    rejected = True
checks.append({"id": "reference-poem-is-still-rejected", "status": "PASS" if rejected else "FAIL"})
conflicted = copy.deepcopy(design)
conflicted["conflicts"] = ["独立合成实际冲突，不允许被过滤或忽略。"]
try:
    bind_design(skeleton, conflicted, {})
    rejected = False
except ValueError:
    rejected = True
checks.append({"id": "nonempty-conflicts-still-block", "status": "PASS" if rejected else "FAIL"})
files = ("services/blueprint/planner.py", "services/blueprint/template_slots.py", "skills/exam-planner/SKILL.md")
record = {"executor": "GPT-6-Astra", "model_calls": 0, "live_state_mutations": False,
          "checks": checks, "slots": rows, "counting_policy": counting,
          "source_files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files}}
OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(checks, ensure_ascii=False))
raise SystemExit(int(any(check["status"] != "PASS" for check in checks)))
