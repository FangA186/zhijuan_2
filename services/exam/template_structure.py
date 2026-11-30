"""Normalize confirmed template structure without exposing paper content."""
from __future__ import annotations

import re
from typing import Any

_SECTION_KEYS = {"section_id", "id", "order", "title", "question_type", "count", "count_source",
                 "scores_source", "total_score_x100", "item_scores_x100", "slots", "material_groups"}
_SLOT_KEYS = {"slot_id", "id", "order", "question_type", "score_x100", "material_group_id", "source_kind"}
_KINDS = {"single_choice", "multiple_choice", "true_false", "fill_blank", "solution",
          "short_answer", "essay", "material_group"}
SCORING_ONLY_KIND = "scoring_only"
_KIND_ALIASES = {
    "constructed_response": "short_answer", "composite": "short_answer",
    "fill_in_blank": "fill_blank", "diagram_based_fill_in": "fill_blank",
    "measurement_and_fill_in": "fill_blank", "comparison": "short_answer",
    "diagram_based_multiple_choice": "multiple_choice",
    "written_calculation": "solution", "calculation": "solution",
    "diagram_based_operation": "solution", "drawing": "solution", "word_problem": "solution",
    "multiple_choice_cloze": "multiple_choice", "multiple_choice_completion": "fill_blank",
    "open_response": "short_answer", "letter_selection": "multiple_choice",
    "listening_word_choice": "multiple_choice", "word_ordering": "short_answer",
}
_SAFE_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")


def _require_source(source: Any, label: str) -> None:
    if not isinstance(source, str) or not source.strip() or source == "unknown":
        raise ValueError(f"模板{label}来源仍待核对")


def _known_int(value: Any, label: str) -> int:
    if isinstance(value, dict):
        _require_source(value.get("source"), label)
        if value.get("value") is None:
            raise ValueError(f"模板{label}仍待核对")
        value = value["value"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"模板{label}无效")
    return value


def _known_text(value: Any) -> str:
    if isinstance(value, dict):
        if value.get("source") == "unknown" or value.get("value") is None:
            return ""
        value = value["value"]
    text = str(value or "")
    if len(text) > 120:
        raise ValueError("模板大题标题过长，请先修正")
    return text


def _safe_slot(slot: dict[str, Any], order: int) -> dict[str, Any]:
    if not isinstance(slot, dict) or set(slot) - _SLOT_KEYS:
        raise ValueError("模板题槽包含不允许的内容")
    kind = _KIND_ALIASES.get(slot.get("question_type"), slot.get("question_type"))
    score = _known_int(slot.get("score_x100"), "题槽分值")
    if kind not in _KINDS - {"material_group"} or score < 1:
        raise ValueError("模板题槽题型或分值无效")
    source_kind = slot.get("source_kind")
    if source_kind is not None and (not isinstance(source_kind, str) or not 1 <= len(source_kind) <= 80):
        raise ValueError("模板来源题型无效")
    slot_id = str(slot.get("slot_id", slot.get("id", f"item-{order}")))
    slot_order = _known_int(slot.get("order", order), "题槽顺序")
    if not _SAFE_ID.fullmatch(slot_id) or slot_order < 1 or slot_order > 200:
        raise ValueError("模板题槽 ID 或顺序无效")
    return {"template_slot_id": slot_id, "order": slot_order, "kind": kind, "score_x100": score,
            **({"source_kind": source_kind} if source_kind is not None else {}),
            **({"material_group_id": str(slot["material_group_id"])} if slot.get("material_group_id") else {})}


def safe_template_structure(structure: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(structure, dict) or not isinstance(structure.get("sections"), list):
        raise ValueError("确认模板缺少结构化大题")
    sections = []
    for order, section in enumerate(structure["sections"], 1):
        if not isinstance(section, dict) or set(section) - _SECTION_KEYS:
            raise ValueError("模板大题包含不允许的内容")
        kind = _KIND_ALIASES.get(section.get("question_type"), section.get("question_type"))
        count = _known_int(section.get("count"), "题数")
        total = _known_int(section.get("total_score_x100"), "大题分值")
        count_source = section.get("count_source")
        if isinstance(section.get("count"), dict):
            count_source = section["count"].get("source")
        _require_source(count_source, "题数")
        scoring_only = kind == SCORING_ONLY_KIND
        if (kind not in _KINDS and not scoring_only) or total < 1 or \
                (scoring_only and count != 0) or (not scoring_only and count < 1):
            raise ValueError("模板大题题型、题数或分值无效")
        item_scores = section.get("item_scores_x100", [])
        if scoring_only and (item_scores or section.get("slots") or section.get("material_groups")):
            raise ValueError("独立评分项不能包含生成题槽")
        if item_scores:
            score_source = section.get("scores_source")
            if any(isinstance(value, dict) for value in item_scores):
                score_source = item_scores[0].get("source") if isinstance(item_scores[0], dict) else score_source
            _require_source(score_source, "逐题分值")
            item_scores = [_known_int(value, "小题分值") for value in item_scores]
        slots = [_safe_slot(slot, index) for index, slot in enumerate(section.get("slots", []), 1)]
        groups = []
        for group_index, group in enumerate(section.get("material_groups", []), 1):
            group_keys = {"material_group_id", "group_id", "id", "title", "order", "slots", "slot_ids"}
            if not isinstance(group, dict) or set(group) - group_keys:
                raise ValueError("模板材料组包含不允许的内容")
            group_id = str(group.get("material_group_id") or group.get("group_id") or group.get("id") or
                           f"{section.get('section_id', section.get('id'))}:material:{group_index}")
            if not _SAFE_ID.fullmatch(group_id):
                raise ValueError("模板材料组 ID 无效")
            if "slot_ids" in group:
                slot_ids = group["slot_ids"]
                if not isinstance(slot_ids, list) or any(not isinstance(value, str) or not _SAFE_ID.fullmatch(value)
                        for value in slot_ids) or len(slot_ids) != len(set(slot_ids)):
                    raise ValueError("模板材料组小题引用无效")
                by_id = {slot["template_slot_id"]: slot for slot in slots}
                if any(slot_id not in by_id for slot_id in slot_ids):
                    raise ValueError("模板材料组引用了不存在的小题")
                group_slots = []
                for slot_id in slot_ids:
                    slot = dict(by_id[slot_id])
                    if slot.get("material_group_id") not in (None, group_id):
                        raise ValueError("小题与模板材料组绑定冲突")
                    slot["material_group_id"] = group_id
                    group_slots.append(slot)
            else:
                group_slots = [_safe_slot(slot, index) for index, slot in enumerate(group.get("slots", []), 1)]
            if not group_slots:
                raise ValueError("模板材料组缺少可核对的小题结构")
            groups.append({"material_group_id": group_id, "title": _known_text(group.get("title", "")),
                           "order": _known_int(group.get("order", group_index), "材料组顺序"), "slots": group_slots})
        section_id = section.get("section_id", section.get("id"))
        if not isinstance(section_id, str) or not _SAFE_ID.fullmatch(section_id) or \
                (slots and len(slots) != count) or (item_scores and len(item_scores) != count):
            raise ValueError("模板大题题槽数量与题数不一致")
        if slots and not item_scores:
            _require_source(section.get("scores_source"), "逐题分值")
        if slots and sum(item["score_x100"] for item in slots) != total or \
                item_scores and sum(item_scores) != total:
            raise ValueError("模板小题分值与大题总分不一致")
        group_slots = [item for group in groups for item in group["slots"]]
        assigned_slots = [item for item in slots if item.get("material_group_id")]
        group_ids = [item["template_slot_id"] for item in group_slots]
        assigned_ids = [item["template_slot_id"] for item in assigned_slots]
        group_membership = {item["template_slot_id"]: group["material_group_id"]
                            for group in groups for item in group["slots"]}
        if groups and (sum(item["score_x100"] for item in group_slots) != sum(item["score_x100"] for item in assigned_slots) or
                       len(group_slots) != len(assigned_slots) or group_ids != assigned_ids or
                       len(set(group_ids)) != len(group_ids) or
                       any(item.get("material_group_id") != group_membership.get(item["template_slot_id"]) for item in slots)):
            raise ValueError("模板材料组小题数、绑定或分值不一致")
        representative = SCORING_ONLY_KIND if scoring_only else \
            ("material_group" if groups else (slots[0]["kind"] if slots else None))
        if kind != representative:
            raise ValueError("模板大题代表题型与逐题结构不一致")
        if kind == "material_group" and (any(len(group["slots"]) > 50 for group in groups)
                or not groups and count > 50):
            raise ValueError("单份共享材料题组超过候选支持的小题上限")
        if not item_scores and not slots and not group_slots and count > 1:
            raise ValueError("模板大题逐题分值仍待核对")
        section_order = _known_int(section.get("order", order), "大题顺序")
        section_title = _known_text(section.get("title", ""))
        if section_order < 1 or section_order > 100 or not section_title:
            raise ValueError("模板大题标题或顺序仍待核对")
        sections.append({"section_id": section_id, "order": section_order, "title": section_title,
            "question_type": kind, "count": count, "total_score_x100": total,
            "item_scores_x100": item_scores, "slots": slots, "material_groups": groups})
    if not any(section["question_type"] != SCORING_ONLY_KIND for section in sections):
        raise ValueError("模板缺少可生成题目")
    total = _known_int(structure.get("total_score_x100"), "总分")
    total_source = structure.get("total_score_source")
    if isinstance(structure.get("total_score_x100"), dict):
        total_source = structure["total_score_x100"].get("source")
    _require_source(total_source, "总分")
    if total < 1 or sum(section["count"] for section in sections) > 200 or \
            len({section["section_id"] for section in sections}) != len(sections) or \
            len({section["order"] for section in sections}) != len(sections):
        raise ValueError("模板大题 ID、顺序或总分无效")
    if sum(section["total_score_x100"] for section in sections) != total:
        raise ValueError("模板大题分值与总分不一致")
    duration = structure.get("duration_minutes")
    if isinstance(duration, dict) and (duration.get("source") == "unknown" or duration.get("value") is None):
        duration = None
    elif duration is not None:
        duration = _known_int(duration, "考试时长")
    return {"schema_version": structure.get("schema_version", 1), "title": _known_text(structure.get("title", "")),
            "total_score_x100": total, "duration_minutes": duration, "sections": sections}
