"""Resolve a teacher-confirmed template into answer-free generation constraints."""
from __future__ import annotations

import copy
from typing import Any
from .template_structure import safe_template_structure

_MATCH_AXES = {"subject", "textbook_grade", "edition", "volume", "textbook_generation",
               "purpose", "province", "city", "school_year", "source_region"}


def _safe_source_match(match: Any) -> dict[str, Any]:
    match = match if isinstance(match, dict) else {}
    result = {key: sorted({item for item in match.get(key, []) if isinstance(item, str) and item in _MATCH_AXES})
              if isinstance(match.get(key), list) else [] for key in ("matched", "mismatched", "unknown")}
    evidence = match.get("evidence") if isinstance(match.get("evidence"), dict) else {}
    warnings = match.get("warnings") if isinstance(match.get("warnings"), list) else []
    result["evidence"] = {key: value[:120] for key, value in evidence.items()
                          if key in _MATCH_AXES and isinstance(value, str)}
    result["warnings"] = [item[:300] for item in warnings if isinstance(item, str)]
    return result


def _template_policy(curriculum: dict[str, Any]) -> dict[str, Any]:
    return {"use": "order_type_score_difficulty_only", "answer_visibility": "teacher_only",
            "copy_source_content": False, "curriculum_match": {
                key: curriculum.get(key) for key in
                ("stage_id", "stage_code", "subject_id", "grade_id", "grade_match", "edition_id",
                 "volume_id", "textbook_generation", "match_warnings")}}


def generation_template(spec: dict[str, Any], *, exam_id: str = "current", include_native: bool = True) -> dict[str, Any]:
    from services.regions import validate_region
    from services.template_search.policy import UploadedReferenceRequired

    if not isinstance(spec.get('confirmed_template'), dict):
        raise UploadedReferenceRequired('REFERENCE_UPLOAD_REQUIRED: 请先上传完整参考卷并确认结构。')

    region = validate_region(spec.get("region"))
    reference = spec.get("confirmed_template")
    if not isinstance(reference, dict) or reference.get("target_region") != region:
        raise ValueError("请先确认与当前省市一致的参考模板")
    textbook_id = spec.get("material_id")
    if not textbook_id:
        raise ValueError("请先选择教材后确认参考模板")
    from services.curriculum.search_context import validate_search_context, validate_search_purpose
    curriculum = validate_search_context({"textbook_id": textbook_id, "subject": spec["subject_label"],
        "grade": spec["grade_label"], "volume": spec.get("module")})
    purpose = validate_search_purpose(spec["purpose"])
    if curriculum["stage_code"] != spec["stage"]:
        raise ValueError("所选教材学段与当前出卷规格不一致")
    from services.template_search.service import TemplateService

    args = {"region": region, "curriculum": curriculum, "purpose": purpose}
    if exam_id != "current":
        args["exam_id"] = exam_id
    selected = TemplateService.get_for_generation(reference, **args)
    if not isinstance(selected, dict):
        raise ValueError("模板确认记录缺少受信版本引用")
    from services.template_search.policy import require_uploaded_reference
    require_uploaded_reference(selected)
    selected_reference = selected.get("confirmed_template", selected)
    if not isinstance(selected_reference, dict):
        raise ValueError("模板确认记录缺少受信版本引用")
    policy = selected.get("policy", selected.get("template_policy", {}))
    if policy.get("original_questions_to_author") is not False or policy.get("answer_visibility") != "teacher_only":
        raise ValueError("模板作者隔离策略无效")
    curriculum_snapshot = selected.get("curriculum")
    if not isinstance(curriculum_snapshot, dict) or curriculum_snapshot != curriculum:
        raise ValueError("教材适用范围缺少受信快照")
    source_match = _safe_source_match(selected.get("match"))
    safe_reference = {key: copy.deepcopy(selected_reference.get(key)) for key in
                      ("template_id", "template_version", "structure_version", "confirmation_id", "target_region")}
    for key in ("template_id", "template_version", "structure_version", "confirmation_id", "target_region"):
        if safe_reference.get(key) != reference.get(key):
            raise ValueError("确认模板版本与当前规格不一致")
    safe = {"source_kind": 'upload', "confirmed_template": safe_reference,
            "curriculum": copy.deepcopy(curriculum_snapshot),
            "purpose": purpose,
            "template_match": source_match,
            "structure": safe_template_structure(copy.deepcopy(selected["structure"])),
            "template_policy": _template_policy(curriculum_snapshot) | {"source_match": source_match}}
    from services.workbench.native_requirements import attach_native_requirements
    return attach_native_requirements(spec, safe, exam_id) if include_native else safe


def verify_current_template(spec: dict[str, Any], snapshot: dict[str, Any], *, exam_id: str = "current") -> None:
    expected = generation_template(spec) if exam_id == "current" else generation_template(spec, exam_id=exam_id)
    if expected != snapshot:
        raise ValueError("确认模板或结构已变化，请重新规划并确认")


def frozen_template_context(spec: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, Any]:
    from services.regions import validate_region

    region = validate_region(spec.get("region"))
    reference = spec.get("confirmed_template")
    if not isinstance(snapshot, dict) or not isinstance(reference, dict):
        raise ValueError("生成任务缺少冻结模板快照")
    from services.template_search.policy import require_uploaded_reference
    require_uploaded_reference(snapshot)
    frozen_reference = snapshot.get("confirmed_template", {})
    if frozen_reference != reference or reference.get("target_region") != region:
        raise ValueError("生成任务的模板快照与规格版本不一致")
    safe = {"source_kind": 'upload', "confirmed_template": copy.deepcopy(reference),
            "curriculum": copy.deepcopy(snapshot.get("curriculum")),
            "structure": copy.deepcopy(snapshot.get("structure")),
            "purpose": snapshot.get("purpose"),
            "template_match": copy.deepcopy(snapshot.get("template_match", {})),
            "template_policy": copy.deepcopy(snapshot.get("template_policy") or
                _template_policy(snapshot.get("curriculum") or {}))}
    if not isinstance(safe["curriculum"], dict) or not isinstance(safe["structure"], dict) or \
            not isinstance(safe["structure"].get("sections"), list):
        raise ValueError("冻结模板快照缺少结构化大题")
    curriculum = safe["curriculum"]
    if (curriculum.get("textbook_id") != spec.get("material_id") or
            curriculum.get("stage_code") != spec.get("stage") or
            curriculum.get("grade") != spec.get("grade_label") or
            curriculum.get("subject") != spec.get("subject_label") or
            curriculum.get("volume") != spec.get("module") or
            safe["purpose"] != spec.get("purpose")):
        raise ValueError("冻结教材或用途与出卷规格不一致")
    return safe


def reference_text_for_originality(spec: dict[str, Any]) -> list[str]:
    from services.template_search.service import TemplateService
    reference = spec.get("confirmed_template") or {}
    text = TemplateService.get_reference_text_for_originality(reference.get("confirmation_id"))
    if isinstance(text, str):
        text = text.splitlines()
    if not isinstance(text, list) or not all(isinstance(item, str) for item in text) or \
            not any(item.strip() for item in text):
        raise ValueError("无法读取已确认模板的受信原创性校验文本")
    return text
