"""Frozen, answer-free template projection and trusted originality source reads."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from services.curriculum.search_context import validate_search_context, validate_search_purpose
from services.regions import validate_region
from .repository import TemplateRepository
from .storage import TemplateFileStore, validate_files
from .structure import parse_structure
from services.workbench.upload_source_purposes import structure_file_refs


def get_for_generation(repository: TemplateRepository, confirmed_template: dict[str, Any], *,
                      region: dict[str, Any], curriculum: dict[str, Any], purpose: str,
                      exam_id: str = "current") -> dict[str, Any]:
    target = validate_region(region)
    canonical_curriculum = validate_search_context(curriculum)
    canonical_purpose = validate_search_purpose(purpose)
    selected = repository.get_current_selection() if exam_id == "current" else repository.get_current_selection(exam_id)
    if not selected or any(selected.get(key) != confirmed_template.get(key) for key in
            ("confirmation_id", "template_id", "template_version", "structure_version", "target_region")):
        raise ValueError("当前参考模板确认已变化，请重新选择")
    if exam_id != "current" and selected.get("exam_id") != exam_id:
        raise ValueError("当前独立会话的模板确认引用已变化")
    confirmation = repository.get_confirmation(confirmed_template["confirmation_id"])
    if not confirmation or confirmation["target_region"] != target or selected["target_region"] != target:
        raise ValueError("模板地区与当前规格不一致")
    if confirmation["curriculum"] != canonical_curriculum or selected["curriculum"] != canonical_curriculum:
        raise ValueError("模板教材适用范围与当前规格不一致")
    if confirmation["purpose"] != canonical_purpose or selected["purpose"] != canonical_purpose:
        raise ValueError("模板考试用途与当前规格不一致")
    template = repository.get_template(confirmation["template_id"], confirmation["template_version"])
    if not template or template["structure_version"] != confirmation["structure_version"]:
        raise ValueError("模板结构版本不可用")
    from .policy import require_uploaded_reference
    require_uploaded_reference(template)
    if not template["complete"] or not template["completeness_evidence"]["source_complete"]:
        raise ValueError("模板原卷完整性未通过")
    if (template["completeness_evidence"]["manual_check_required"]
            and not confirmation["source_completeness_acknowledged"]):
        raise ValueError("模板原卷完整性尚未由教师核对")
    # DEV-032：与模板确认一致，不凭待核对标记拒绝后续生成。
    # if any(item.get("blocking") for item in template["review_items"]):
    #     raise ValueError("模板仍有结构待核对项")
    _validate_safe_structure(template["structure"])
    return {"source_kind": template['source_kind'],
        "template_id": template["template_id"], "template_version": template["template_version"],
        "structure_version": template["structure_version"], "confirmation_id": confirmation["confirmation_id"],
        "corrections_version": confirmation["corrections_version"], "target_region": target,
        "source_region": template["source_region"], "curriculum": deepcopy(canonical_curriculum), "purpose": canonical_purpose,
        "confirmed_at": confirmation["confirmed_at"], "match": deepcopy(template["match"]),
        "structure": deepcopy(template["structure"]),
        "policy": {"reference_use": "section-order-and-difficulty-only", "original_questions_to_author": False,
                   "answer_visibility": "teacher_only"}}


def _validate_safe_structure(structure: dict[str, Any]) -> None:
    if structure.get("answer_visibility") != "teacher_only" or not structure.get("sections"):
        raise ValueError("模板公开结构无效")
    for section in structure["sections"]:
        slots = section.get("slots", [])
        scores = section.get("item_scores_x100") or []
        if section.get("count") != len(slots) or section.get("count") != len(scores):
            raise ValueError("模板子题数量或分值仍待核对")
        if any(slot.get("score_x100") != score or not slot.get("question_type")
               for slot, score in zip(slots, scores)):
            raise ValueError("模板子题类型或分值仍待核对")
        slot_ids = [slot.get("slot_id") for slot in slots]
        if len(slot_ids) != len(set(slot_ids)) or [slot.get("order") for slot in slots] != list(range(1, len(slots) + 1)):
            raise ValueError("模板题槽顺序或ID重复")
        groups = section.get("material_groups", [])
        grouped_ids = [slot_id for group in groups for slot_id in group.get("slot_ids", [])]
        assigned_ids = [slot["slot_id"] for slot in slots if slot.get("material_group_id")]
        representative = "material_group" if groups else (slots[0].get("question_type") if slots else None)
        if section.get("question_type") != representative:
            raise ValueError("模板大题代表题型与逐题结构不一致")
        if section.get("question_type") == "material_group":
            prefix = f"mg_{section['section_id']}_"
            group_numbers = sorted(int(group["group_id"][len(prefix):]) for group in groups
                if isinstance(group.get("group_id"), str) and group["group_id"].startswith(prefix)
                and group["group_id"][len(prefix):].isdigit())
            if (not groups or not assigned_ids or len(group_numbers) != len(groups)
                    or group_numbers != list(range(1, len(groups) + 1))
                    or grouped_ids != assigned_ids or len(set(grouped_ids)) != len(assigned_ids)):
                raise ValueError("共享材料子题关联无效")
            membership = {slot_id: group["group_id"] for group in groups for slot_id in group["slot_ids"]}
            if any(slot.get("material_group_id") != membership.get(slot["slot_id"]) for slot in slots):
                raise ValueError("共享材料子题绑定不一致")
        elif groups or assigned_ids:
            raise ValueError("非材料大题包含材料绑定")


def get_reference_text_for_originality(confirmation_id: str, *, repository: TemplateRepository | None = None,
                                       files: TemplateFileStore | None = None) -> str:
    repo = repository or TemplateRepository()
    confirmation = repo.get_confirmation(confirmation_id)
    if not confirmation:
        raise ValueError("模板确认不存在")
    snapshot = repo.get_template(confirmation["template_id"], confirmation["template_version"])
    from .policy import require_uploaded_reference
    require_uploaded_reference(snapshot)
    if not snapshot or not snapshot["complete"] or not snapshot["completeness_evidence"]["source_complete"]:
        raise ValueError("模板原件不完整")
    file_store = files or TemplateFileStore()
    file_items = [(asset["filename"], file_store.read(asset["storage_key"])) for asset in structure_file_refs(snapshot)]
    text=parse_structure(validate_files(file_items))["question_text"]
    if text.strip():return text
    from services.template_documents.repository import TemplateDocumentRepository
    from .originality_ocr import saved_ocr_text
    bundle=TemplateDocumentRepository(repo.jobs).get_source_bundle(confirmation['template_id'])
    return saved_ocr_text(bundle,file_items)
