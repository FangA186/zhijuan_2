"""Project the light structure into the existing confirmed-template service."""
from __future__ import annotations

import copy

from services.template_search.repository import TemplateRepository
from services.exam.template_structure import _KINDS as _SUPPORTED_STRUCTURE_KINDS, SCORING_ONLY_KIND, _KIND_ALIASES

_SUPPORTED_LEAF_KINDS = _SUPPORTED_STRUCTURE_KINDS - {"material_group"}
_NONBLOCKING_UNRESOLVED = {"版式", "layout", "paper_size", "layout.paper_size", "columns",
    "layout.columns", "font_size", "font_size_pt", "layout.font_size_pt", "source_region",
    "header.source_region", "来源地区", "duration", "duration_minutes", "header.duration_minutes",
    "考试时长", "student_fields", "header.student_fields", "学生信息栏", "卷头标题", "header.title",
    "sections[*].questions[*].answer_space.lines", "sections[*].questions[*].answer_space.height_mm",
    "时长", "纸张类型", "分栏数", "字号"}
_SOURCE_KIND_MAP = {"listening_multiple_choice": "single_choice", "listening_fill_blank": "fill_blank",
    "dialogue_completion": "fill_blank", "cloze_multiple_choice": "single_choice",
    "reading_comprehension_multiple_choice": "single_choice", "reading_short_answer": "short_answer",
    "word_bank_fill": "fill_blank", "word_bank_fill_in": "fill_blank",
    "guided_writing": "essay", "writing": "essay",
    "judgment_with_reason": "short_answer", "judgment": "true_false",
    "matching": "short_answer", "image_description": "short_answer",
    "picture_description": "short_answer", "scenario_analysis": "short_answer",
    "material_analysis": "short_answer", "situation_analysis": "short_answer",
    "fill_in": "fill_blank", "short_response": "short_answer", "multiple_choice": "multiple_choice",
    "sentence_editing": "short_answer", "sentence_transformation": "short_answer",
    "sentence_imitation": "short_answer", "word_choice": "single_choice",
    "table_completion": "fill_blank", "multiple_choice_with_justification": "short_answer",
    "composition": "essay", "sentence_completion": "fill_blank",
    "activity_design": "short_answer", "word_explanation": "short_answer",
    "translation": "short_answer", "text_completion": "fill_blank",
    "composite": "short_answer", "reading": "short_answer",
    "reading_comprehension": "short_answer", "cloze": "single_choice",
    "cloze_fill": "fill_blank", "poetry_appreciation": "short_answer",
    "poem_appreciation": "short_answer", "recitation": "fill_blank",
    "dictation": "fill_blank", "practical_writing": "essay",
    "micro_writing": "short_answer", "comprehensive": "short_answer",
    "oral_expression": "short_answer"}
_SOURCE_KIND_MAP = {**_KIND_ALIASES, **_SOURCE_KIND_MAP}



def _kind_mappings(rows):
    mappings = {}
    for row in rows or []:
        if not isinstance(row, dict) or row.get("teacher_confirmed") is not True:
            raise ValueError("题型调整必须来自教师明确确认")
        key = (row.get("section_id"), row.get("source_kind"))
        target = row.get("target_kind")
        if not all(isinstance(item, str) and item for item in key) or target not in _SUPPORTED_LEAF_KINDS:
            raise ValueError("题型调整目标或来源无效")
        mappings[key] = target
    return mappings


def _leaves(question, inherited_group=None):
    group = question.get("material_group_id") or inherited_group
    if question.get("children"):
        for child in question["children"]: yield from _leaves(child, group)
    else: yield question, group


def _legacy_scoring_only(structure, section):
    score = section.get("score_x100")
    if section.get("questions") or type(score) is not int or score < 1:
        return False
    scores = [row.get("score_x100") for row in structure.get("sections", [])]
    total = structure.get("header", {}).get("total_score_x100")
    return type(total) is int and all(type(value) is int for value in scores) and sum(scores) == total


def project_structure(structure, kind_mappings=None):
    explicit = _kind_mappings(kind_mappings)
    sections, issues = [], []
    for index, section in enumerate(structure["sections"], 1):
        if _legacy_scoring_only(structure, section):
            sections.append({"section_id": section["id"], "order": index, "title": section["title"],
                "question_type": SCORING_ONLY_KIND, "count": 0, "count_source": "structure",
                "total_score_x100": section["score_x100"], "item_scores_x100": [],
                "scores_source": None, "slots": [], "material_groups": []})
            continue
        leaves = [leaf for question in section["questions"] for leaf in _leaves(question)]
        groups, slots, scores, all_scores_known = {}, [], [], True
        kind_unmapped = False
        sec_kinds = [q.get("kind") for q in section.get("questions", []) if q.get("kind")]
        sec_fb = (_SOURCE_KIND_MAP.get(sec_kinds[0]) or sec_kinds[0]) if sec_kinds else "short_answer"
        if sec_fb not in _SUPPORTED_LEAF_KINDS: sec_fb = "short_answer"
        for order, (question, group_id) in enumerate(leaves, 1):
            if question.get("score_x100") is None: all_scores_known = False
            else: scores.append(question["score_x100"])
            if group_id: groups.setdefault(group_id, []).append(f"{section['id']}:slot:{order}")
            source_kind = question.get("kind")
            question_type = explicit.get((section["id"], source_kind), _SOURCE_KIND_MAP.get(source_kind, source_kind))
            kind_unmapped = kind_unmapped or not question_type or question_type not in _SUPPORTED_LEAF_KINDS
            slots.append({"slot_id": f"{section['id']}:slot:{order}", "order": order,
                "question_type": question_type,
                **({"source_kind": source_kind} if isinstance(source_kind, str) and source_kind else {}),
                "score_x100": question.get("score_x100"), "material_group_id": group_id})
        if not all_scores_known and leaves: issues.append({"code": "SECTION_SCORES_UNKNOWN", "blocking": True,
            "message": f"{section['title']} 的逐题分值仍待确认"})
        group_prefix = f"mg_{section['id']}_"
        old_group_ids = list(dict.fromkeys(slot["material_group_id"] for slot in slots if slot.get("material_group_id")))
        group_ids = {old: f"{group_prefix}{idx}" for idx, old in enumerate(old_group_ids, 1)}
        for slot in slots:
            if slot.get("material_group_id"): slot["material_group_id"] = group_ids[slot["material_group_id"]]
        material_groups = [{"group_id": group_ids[old], "slot_ids": groups[old]} for old in old_group_ids]
        kinds = {slot["question_type"] for slot in slots}
        if len(kinds) > 1 and not material_groups:
            mg_id = f"mg_{section['id']}_1"
            for slot in slots: slot["material_group_id"] = mg_id
            material_groups = [{"group_id": mg_id, "slot_ids": [slot["slot_id"] for slot in slots]}]
        section_total = section.get("score_x100")
        if section_total is None and all_scores_known and scores: section_total = sum(scores)
        kind = "material_group" if material_groups else (slots[0]["question_type"] if slots else None)
        sections.append({"section_id": section["id"], "order": index, "title": section["title"],
            "question_type": kind, "count": len(slots), "count_source": "structure",
            "total_score_x100": section_total, "item_scores_x100": scores if all_scores_known else [],
            "scores_source": "structure" if all_scores_known and scores else None, "slots": slots,
            "material_groups": material_groups})
        if kind_unmapped:
            issues.append({"code": "STRUCTURE_KIND_UNMAPPED", "blocking": True,
                "message": f"{section['title']} 存在未确定或尚未支持的题型，需核对后才能用于命题"})
    nonblocking = {item.casefold() for item in _NONBLOCKING_UNRESOLVED}
    for issue in structure.get("unresolved", []):
        f = str(issue.get("field", "")).strip().casefold()
        is_nb = f in nonblocking or any(k in f for k in ("answer_space", "number_label", "source_region", "layout"))
        issues.append({"code": "STRUCTURE_UNRESOLVED", "blocking": not is_nb,
            "message": issue["field"] + "：" + issue["reason"]})
    if structure["header"]["total_score_x100"] is None:
        issues.append({"code": "TOTAL_SCORE_UNKNOWN", "blocking": True, "message": "卷面总分仍待确认"})
    adaptations = [{"section_id": section_id, "source_kind": source_kind, "target_kind": target}
        for (section_id, source_kind), target in explicit.items()]
    total_score = structure["header"]["total_score_x100"]
    return {"schema_version": 1, "title": structure["header"]["title"],
        "total_score_x100": total_score,
        "total_score_source": "structure" if total_score is not None else "unknown",
        "duration_minutes": structure["header"]["duration_minutes"],
        "sections": sections, "answer_visibility": "teacher_only",
        "source_kind_adaptations": adaptations}, issues


def apply_template_kind_mappings(structure, rows):
    """Change only teacher-confirmed generator kinds; preserve source_kind and all scores."""
    import copy
    explicit = _kind_mappings(rows)
    result = copy.deepcopy(structure)
    issues = [item for item in result.get("review_items", [])
        if item.get("code") not in {"STRUCTURE_KIND_UNMAPPED", "SECTION_TYPE_MIXED"}]
    adaptations = []
    for section in result.get("sections", []):
        kinds = set()
        for slot in section.get("slots", []):
            source = slot.get("source_kind") or slot.get("question_type")
            target = explicit.get((section["section_id"], source), _SOURCE_KIND_MAP.get(source, source))
            if source == "listening_image_selection" and (section["section_id"], source) not in explicit:
                target = source
            if target not in _SUPPORTED_LEAF_KINDS:
                issues.append({"code": "STRUCTURE_KIND_UNMAPPED", "blocking": True,
                    "message": f"{section['title']} 的{source}题型尚未确认生成方式"})
            else:
                slot["question_type"] = target
                if source != target:
                    slot["source_kind"] = source
                    adaptations.append({"section_id": section["section_id"],
                        "source_kind": source, "target_kind": target})
                kinds.add(target)
        groups = section.get("material_groups", [])
        if groups:
            section["question_type"] = "material_group"
        elif len(kinds) == 1:
            section["question_type"] = next(iter(kinds))
        elif len(kinds) > 1:
            issues.append({"code": "SECTION_TYPE_MIXED", "blocking": True,
                "message": f"{section['title']} 含多种生成题型，需在对话中拆分或明确处理"})
    result["review_items"] = issues
    result["source_kind_adaptations"] = adaptations
    return result


def save_structure_version(template_id, structure, bundle, *, target_region=None, curriculum=None, purpose=None,
                           kind_mappings=None, invalidate_current=True):
    repository = TemplateRepository()
    current = repository.get_template(template_id)
    if not current or current.get("source_kind") != "upload": raise ValueError("工作区原卷模板不存在")
    projected, issues = project_structure(structure, kind_mappings)
    snapshot = {**copy.deepcopy(current), "template_version": current["template_version"] + 1,
        "structure_version": current["structure_version"] + 1, "structure": projected,
        "title": structure["header"]["title"], "target_region": target_region or current.get("target_region"),
        "source_region": None, "source_region_evidence": structure["header"].get("source_region"),
        "curriculum": curriculum or current.get("curriculum"), "purpose": purpose or current.get("purpose"),
        "complete": bool(bundle.get("complete")) and not bundle.get("errors"),
        "candidate_eligible": False, "review_items": issues,
        "parse_warnings": [item["message"] for item in issues], "match": {"matched": [], "mismatched": [], "unknown": []},
        "completeness_evidence": {"source_complete": bool(bundle.get("complete")) and not bundle.get("errors"),
            "manual_check_required": bool(bundle.get("manual_check_required", True)),
            "page_count": len(bundle.get("pages", [])), "missing_pages": []}}
    repository.save_version(template_id, snapshot, invalidate_current=invalidate_current)
    return snapshot
