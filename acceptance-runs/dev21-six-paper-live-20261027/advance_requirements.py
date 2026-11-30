"""六份样本：只提交出卷要求（不触发生成），验证要求阶段对任意试卷不报错。

用法：`.venv/bin/python acceptance-runs/dev21-six-paper-live-20261027/advance_requirements.py [--confirm] [文件名片段...]`
不加 --confirm 时 confirm_and_continue=False，只保存要求；结果写入 requirements-results.json。
"""
import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CLIENT = httpx.Client(base_url="http://127.0.0.1:8000", timeout=120, trust_env=False)
REGIONS = {"湖南": ("430000", "430100"), "长沙": ("430000", "430100"),
           "云南": ("530000", "530100"), "昆明": ("530000", "530100"),
           "陕西": ("610000", "610300"), "宝鸡": ("610000", "610300")}


def _visible_materials(subject, grade):
    from services.curriculum import curriculum_service
    return [m for m in curriculum_service.repo.get_all_materials()
            if m.is_visible and m.subject_name == subject and m.grade_name == grade]


def _pick_material(subject, grade, hint):
    candidates = _visible_materials(subject, grade)
    if not candidates:
        return None
    want_up = any(word in hint for word in ("期中", "上册", "第一学期", "上学期"))
    want_down = any(word in hint for word in ("下册", "第二学期", "下学期"))
    ordered = sorted(candidates, key=lambda m: (
        0 if (want_up and m.term_name.endswith("上册")) else
        1 if (want_down and m.term_name.endswith("下册")) else 2,
        m.title))
    return ordered[0]


def _scope_topics(material_id):
    from services.curriculum import curriculum_service
    tree = curriculum_service.repo.get_chapter_tree(material_id) or []
    titles = [node.get("title") for node in tree if isinstance(node, dict) and node.get("title")]
    return titles or ["全册"]


GRADES = ("一年级", "二年级", "三年级", "四年级", "五年级", "六年级", "七年级", "八年级",
          "九年级", "高一", "高二", "高三")
SUBJECTS = ("道德与法治", "语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "科学")


def _infer(hint, known):
    subject = known.get("subject_label") or next((item for item in SUBJECTS if item in hint), None)
    grade = known.get("grade_label") or next((item for item in GRADES if item in hint), None)
    if grade is None and any(word in hint for word in ("中考", "初中学业水平考试")):
        grade = "九年级"
    if grade is None and "高考" in hint:
        grade = "高三"
    return subject, grade


def _region(hint):
    for key, (province, city) in REGIONS.items():
        if key in hint:
            return {"province_code": province, "city_code": city}
    return {"province_code": "110000", "city_code": "110100"}


def prepare(session_id, confirm):
    snapshot = CLIENT.get(f"/v1/workbench/sessions/{session_id}").json()
    guidance = snapshot.get("guidance") or {}
    known = guidance.get("known_values") or {}
    summary = guidance.get("template_summary") or {}
    hint = " ".join(filter(None, [snapshot.get("title") or "", summary.get("title") or "",
                                  summary.get("source_region") or ""]))
    subject, grade = _infer(hint, known)
    material = _pick_material(subject, grade, hint) if subject and grade else None
    if material is None:
        return {"session_id": session_id, "result": "NO_MATERIAL",
                "error": f"目录中没有 {subject}/{grade} 的可用教材"}
    values = {
        "subject_label": subject, "grade_label": grade,
        "module": material.term_name, "textbook": material.title, "material_id": material.id,
        "region": _region(hint), "purpose": "formal",
        "taught_scope": {"topics": _scope_topics(material.id), "excluded_topics": [],
                         "permitted_methods": []},
    }
    for key in ("duration_minutes", "total_score_x100"):
        if known.get(key):
            values[key] = known[key]
    body = {"target_version": snapshot["version"], "values": values,
            "confirm_and_continue": confirm, "acknowledge_source_completeness": True}
    response = CLIENT.post(f"/v1/workbench/sessions/{session_id}/guidance",
                           headers={"Idempotency-Key": f"dev21-req-{session_id}-{confirm}"},
                           json=body)
    record = {"session_id": session_id, "confirm": confirm, "status": response.status_code,
              "material": material.title, "values": values}
    if response.is_success:
        after = response.json()
        record["guidance_stage"] = (after.get("guidance") or {}).get("stage")
        record["workflow"] = (after.get("workflow") or {}).get("stage")
        record["can_generate"] = (after.get("capabilities") or {}).get("can_generate")
        record["generation_reason"] = (after.get("capabilities") or {}).get("generation_reason")
        record["result"] = "CONFIRMED" if record["guidance_stage"] != "blocked" else "BLOCKED"
    else:
        record["result"] = "REJECTED"
        record["error"] = response.json().get("detail")
    return record


def main():
    argv = sys.argv[1:]
    confirm = "--confirm" in argv
    needles = [item for item in argv if item != "--confirm"]
    parsed = [row for row in json.loads((HERE / "parse-results.json").read_text())
              if row.get("result") == "PARSED"]
    out = HERE / "requirements-results.json"
    existing = {row["session_id"]: row for row in json.loads(out.read_text())} if out.exists() else {}
    for row in parsed:
        if needles and not any(needle in row["name"] for needle in needles):
            continue
        previous = existing.get(row["session_id"]) or {}
        if previous.get("status") == 200 and previous.get("confirm", False) == confirm:
            continue
        record = prepare(row["session_id"], confirm)
        record["name"] = row["name"]
        existing[row["session_id"]] = record
        out.write_text(json.dumps(list(existing.values()), ensure_ascii=False, indent=2))
        print(row["name"][:26], "->", record["result"], record.get("guidance_stage"),
              str(record.get("error"))[:180], flush=True)


if __name__ == "__main__":
    main()
