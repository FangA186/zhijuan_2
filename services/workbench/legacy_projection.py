"""Project an already-confirmed uploaded template without invoking a model."""
from __future__ import annotations
from .source_reference_groups import preview_assets

from services.exam.template_generation import generation_template
from services.template_search.service import TemplateService


def legacy_template(spec):
    if not isinstance(spec, dict) or not isinstance(spec.get("confirmed_template"), dict): return None, []
    try: frozen = generation_template(spec)
    except Exception: return None, []
    source = frozen["structure"]
    template_id = frozen["template_id"]
    template = TemplateService.get_template(template_id, frozen["template_version"])
    if not template: return None, []
    sections, groups = [], []
    for section in source.get("sections", []):
        questions = [{"id": slot["slot_id"], "number_label": str(slot["order"]),
            "kind": slot.get("question_type"), "score_x100": slot.get("score_x100"),
            "source_pages": [], "material_group_id": slot.get("material_group_id"),
            "answer_space": {"lines": None, "height_mm": None}, "children": []}
            for slot in section.get("slots", [])]
        sections.append({"id": section["section_id"], "title": section["title"],
            "score_x100": section.get("total_score_x100"), "questions": questions})
        for group in section.get("material_groups", []):
            groups.append({"id": group["group_id"], "question_ids": group["slot_ids"], "source_pages": []})
    value = {"schema_version": 1, "template_id": template_id, "version": frozen["structure_version"],
        "header": {"title": source.get("title") or template.get("title", ""),
            "total_score_x100": source.get("total_score_x100"), "duration_minutes": source.get("duration_minutes"),
            "student_fields": [], "source_region": None},
        "layout": {"paper_size": None, "columns": None, "font_size_pt": None},
        "sections": sections, "material_groups": groups,
        "unresolved": [{"field": "版式", "reason": "历史版本没有保存纸张、分栏和字号"},
                       {"field": "原卷页码", "reason": "历史结构没有题目来源页码映射"}]}
    files = []
    assets = template.get("file_refs", [])
    for asset in assets:
        if asset.get("role") != "original": continue
        url = f"/v1/exams/templates/{template_id}/assets/{asset['asset_id']}"
        preview = url if asset["media_type"] == "application/pdf" else None
        if asset["media_type"].endswith("wordprocessingml.document"):
            bundle = TemplateService._parts()[0]
            from services.template_documents.repository import TemplateDocumentRepository
            saved = TemplateDocumentRepository(jobs=bundle.jobs).get_source_bundle(template_id)
            pdf = next((ref for ref in preview_assets(saved)
                if ref.get("role") == "document_pdf" and ref.get("source_asset_id") == asset["asset_id"]), None)
            if pdf: preview = f"/v1/exams/templates/{template_id}/assets/{pdf['asset_id']}"
        files.append({"id": asset["asset_id"], "kind": "original", "name": asset["filename"],
            "version": frozen["template_version"], "status": "READY", "media_type": asset["media_type"],
            "template_id": template_id, "download_url": url, "preview_url": preview})
    return value, files
