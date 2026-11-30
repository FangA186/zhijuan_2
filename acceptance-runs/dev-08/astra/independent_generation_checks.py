"""Astra independent boundary checks; synthetic fixtures, no external calls."""
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.blueprint.generator import BlueprintGenerator
from services.exam.generation_context import author_input
from services.exam.template_structure import safe_template_structure
from services.validators import validate_candidate

OUT = Path(__file__).resolve().parent
FIXTURES = ROOT / "tests/fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text())


def base():
    spec = fixture("dev08-chinese-spec.json")
    template = fixture("dev08-template-snapshot.json")
    template["structure"] = safe_template_structure(template["structure"])
    plan = BlueprintGenerator.generate(spec, template_context=template)
    slot = plan["slots"][0]
    candidate = author_input(spec, slot, "independent-group")["output_skeleton"]
    candidate["public"]["prompt"] = [{"type": "text", "text": "合成的江边景物阅读材料。"}]
    for question in candidate["public"]["children"]:
        question["prompt"] = [{"type": "text", "text": "阅读《赤壁赋》，概括景物描写所体现的情感。"}]
    for answer in candidate["private"]["answers"]:
        answer["accepted_answers"] = [{"value": "合成答案", "format": "text", "conditions": "合理即可"}]
    return spec, template, plan, slot, candidate


def checks(candidate, slot, spec, reference=("与本次合成题目无关的原创性对照文本。",)):
    result = validate_candidate(candidate, slot, spec, reference_text=list(reference))
    return {item["check_code"]: item["status"] for item in result["rule_checks"]}


def run():
    records = []
    spec, template, plan, slot, candidate = base()
    spec["subject_code"], spec["subject_label"] = "math", "数学"
    spec["taught_scope"]["topics"] = ["已选代数考点"]
    for section in spec["sections"]:
        section["topics"] = ["未选择的概率考点"]
    try:
        leaked = BlueprintGenerator.generate(spec, template_context=template)
        actual = [item["target_topic"] for item in leaked["slots"]]
        rejected = False
    except ValueError as exc:
        actual, rejected = str(exc), True
    records.append({"id": "ASTRA-GEN-01", "title": "模板模式拒绝未选择章节",
                    "status": "PASS" if rejected else "FAIL", "actual": actual})

    spec, template, plan, slot, candidate = base()
    result = checks(candidate, slot, spec, ("本卷选自《赤壁赋》",))
    records.append({"id": "ASTRA-GEN-02", "title": "教师选同一古诗文不应误报未选择",
                    "status": "PASS" if result["CHINESE_POETRY_CONTENT"] != "FAIL" else "FAIL",
                    "actual": result})

    for suffix, field in (("03", "score_x100"), ("04", "kind")):
        spec, template, plan, slot, candidate = base()
        first, second = candidate["public"]["children"]
        first[field], second[field] = second[field], first[field]
        if field == "score_x100":
            for question, answer in zip(candidate["public"]["children"], candidate["private"]["answers"]):
                answer["rubric"][0]["score_x100"] = question["score_x100"]
        result = checks(candidate, slot, spec)
        records.append({"id": f"ASTRA-GEN-{suffix}", "title": f"材料小题变更 {field} 必须失败",
                        "status": "PASS" if "FAIL" in result.values() else "FAIL", "actual": result})

    spec, template, plan, slot, candidate = base()
    orders = [child["order"] for item in plan["slots"] for child in item.get("child_slots", [])]
    records.append({"id": "ASTRA-GEN-05", "title": "两材料组小题序号连续",
                    "status": "PASS" if orders == [1, 2, 3, 4] else "FAIL", "actual": orders})
    files = ["services/blueprint/template_slots.py", "services/blueprint/generator.py",
             "services/blueprint/topic_scope.py", "services/validators/candidate.py",
             "services/validators/material_groups.py", "services/validators/originality.py"]
    result = {"schema": "dev08-independent-review-v1", "real_model_calls": False,
              "executor": "GPT-6-Astra independent acceptance, second round",
              "source_files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files},
              "checks": records}
    target = OUT / (sys.argv[1] if len(sys.argv) > 1 else "generation-boundaries-initial.json")
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(records, ensure_ascii=False, indent=2))
    return int(any(item["status"] == "FAIL" for item in records))


if __name__ == "__main__":
    raise SystemExit(run())
