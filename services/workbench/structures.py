"""Allowlisted, answer-free TemplateStructureV1 validation."""
from __future__ import annotations

import re
from typing import Any
import json
from pathlib import Path
import jsonschema

FORBIDDEN = {"stem", "body", "text", "content", "material", "passage", "options",
             "answer", "answers", "analysis", "explanation", "solution"}


def validate_structure(value: Any) -> dict[str, Any]:
    schema_path = Path(__file__).resolve().parents[2] / "contracts/template-structure-v1.schema.json"
    try: jsonschema.validate(value, json.loads(schema_path.read_text(encoding="utf-8")))
    except jsonschema.ValidationError as exc:
        path = "/".join(str(item) if isinstance(item, int) else
                        item if isinstance(item, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,47}", item)
                        else "*" for item in exc.absolute_path) or "root"
        error = ValueError(f"TemplateStructureV1 schema invalid at {path}")
        error.diagnostic_code = f"{exc.validator}:{path}"
        raise error from exc

    def inspect(node):
        if isinstance(node, dict):
            if set(k.casefold() for k in node) & FORBIDDEN:
                raise ValueError("结构中包含禁止保存的题目正文或答案字段")
            for child in node.values(): inspect(child)
        elif isinstance(node, list):
            for child in node: inspect(child)

    inspect(value)
    header, layout, sections = value.get("header"), value.get("layout"), value.get("sections")
    if not isinstance(header, dict) or not isinstance(layout, dict) or not isinstance(sections, list):
        raise ValueError("结构缺少卷头、版式或大题")
    if not sections:
        error = ValueError("参考卷未包含任何大题或试题；请确认参考卷不是试卷说明、考试大纲或答题卡")
        error.diagnostic_code = "EMPTY_SECTIONS"
        raise error
    if layout["paper_size"] is not None and not layout["paper_size"].strip():
        raise ValueError("纸张类型无效")
    if layout["columns"] is not None and (isinstance(layout["columns"], bool) or not 1 <= layout["columns"] <= 3):
        raise ValueError("分栏数无效")
    total = header.get("total_score_x100")
    if len(header["title"]) > 100 or "\n" in header["title"]:
        raise ValueError("卷头标题过长或包含换行")
    if any(not label or len(label) > 12 or re.search(r"[0-9:：\s]", label) for label in header["student_fields"]):
        raise ValueError("学生信息栏只能包含空白字段标签")
    if total is not None and (isinstance(total, bool) or not isinstance(total, int) or total < 1):
        raise ValueError("总分必须为正整数 score_x100 或 null")
    seen, question_ids, question_groups, question_children, question_count = set(), set(), {}, {}, 0

    def question(item):
        nonlocal question_count
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ValueError("小题结构缺少稳定 ID")
        if item["id"] in seen: raise ValueError("结构 ID 重复")
        if len(item["number_label"]) > 20: raise ValueError("题号过长")
        seen.add(item["id"])
        question_ids.add(item["id"])
        question_count += 1
        if item.get("material_group_id") is not None:
            question_groups[item["id"]] = item["material_group_id"]
        score = item.get("score_x100")
        if score is not None and (isinstance(score, bool) or not isinstance(score, int) or score < 1):
            raise ValueError("小题分值必须为正整数 score_x100 或 null")
        children = item.get("children", [])
        if not isinstance(children, list): raise ValueError("子题必须为数组")
        question_children[item["id"]] = [child["id"] for child in children if isinstance(child, dict) and "id" in child]
        values = [question(child) for child in children]
        if children:
            child_total = sum(amount for amount, _ in values)
            children_known = all(complete for _, complete in values)
            if score is not None and children_known and score != child_total:
                raise ValueError("父题分值与子题分值不一致")
            return child_total, children_known
        return (score or 0, score is not None)

    section_score, section_known, section_ids = 0, True, set()
    for section in sections:
        if not isinstance(section, dict) or not isinstance(section.get("questions"), list):
            raise ValueError("大题结构无效")
        if section["id"] in section_ids: raise ValueError("大题 ID 重复")
        section_ids.add(section["id"])
        seen.add(section["id"])
        if not section["title"] or len(section["title"]) > 120:
            raise ValueError("大题标题为空或过长")
        score = section.get("score_x100")
        if score is None: section_known = False
        elif isinstance(score, bool) or not isinstance(score, int) or score < 0:
            raise ValueError("大题分值必须为非负整数 score_x100 或 null")
        else: section_score += score
        values = [question(item) for item in section["questions"]]
        if not values: continue
        section_questions = sum(amount for amount, _ in values)
        questions_known = all(complete for _, complete in values)
        if score is not None and questions_known and score != section_questions:
            raise ValueError("小题分值合计与大题分值不一致")
    if not sections or question_count == 0: raise ValueError("空结构不能作为可用模板")
    if total is not None and section_known and section_score != total:
        raise ValueError("大题分值合计与卷面总分不一致")
    groups = value["material_groups"]
    group_ids = [group["id"] for group in groups]
    if len(group_ids) != len(set(group_ids)): raise ValueError("共享材料组 ID 重复")
    if any(set(group["question_ids"]) - question_ids for group in groups):
        raise ValueError("共享材料组引用了不存在的小题")
    group_questions = [qid for group in groups for qid in group["question_ids"]]
    if len(group_questions) != len(set(group_questions)):
        raise ValueError("共享材料组小题引用重复")

    def _descendants(qid):
        for cid in question_children.get(qid, []):
            yield cid
            yield from _descendants(cid)

    expected_group = {}
    for group in groups:
        for qid in group["question_ids"]:
            for target_id in (qid, *_descendants(qid)):
                if target_id in expected_group and expected_group[target_id] != group["id"]:
                    raise ValueError("小题被重复分配至多个共享材料组")
                expected_group[target_id] = group["id"]

    for qid, gid in question_groups.items():
        if expected_group.get(qid) != gid:
            raise ValueError("共享材料组小题绑定冲突")

    for qid in group_questions:
        if qid not in question_groups and not any(cid in question_groups for cid in _descendants(qid)):
            raise ValueError("共享材料组未绑定小题")
    return value
