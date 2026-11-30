"""Public service boundary for template upload, confirmation and frozen use."""
from __future__ import annotations

from typing import Any

from .confirmations import TemplateConfirmations
from .generation import get_for_generation, get_reference_text_for_originality
from .records import TemplateRecords
from .repository import TemplateRepository
from .storage import TemplateFileStore
from services.workbench.source_reference_groups import preview_assets


class TemplateService:
    @classmethod
    def _parts(cls, repository=None, files=None):
        repo = repository or TemplateRepository()
        return repo, TemplateRecords(repo, files or TemplateFileStore())

    @classmethod
    def create_uploaded(cls, files: list[tuple[str, bytes]], **context: Any) -> dict[str, Any]:
        _, records = cls._parts()
        return records.create_upload(files, **context)

    @classmethod
    def create_search_candidate(cls, files: list[tuple[str, bytes]], **context: Any) -> dict[str, Any]:
        _, records = cls._parts()
        return records.create_search_candidate(files, **context)

    @classmethod
    def get_template(cls, template_id: str, version: int | None = None) -> dict[str, Any] | None:
        repo, records = cls._parts()
        template = records.get(template_id, version)
        selected = repo.get_current_selection()
        if template and selected and selected["template_id"] == template_id:
            template["current_confirmation_id"] = selected["confirmation_id"]
        return template

    @classmethod
    def get_current_selection(cls, exam_id: str = "current") -> dict[str, Any] | None:
        repo = TemplateRepository()
        selected = repo.get_current_selection() if exam_id == "current" else repo.get_current_selection(exam_id)
        if selected:
            template = repo.get_template(selected['template_id'], selected['template_version'])
            selected = {**selected, 'source_kind': template.get('source_kind') if template else None}
        return selected

    @classmethod
    def read_asset(cls, template_id: str, asset_id: str):
        repo, records = cls._parts()
        found = records.read_asset(template_id, asset_id)
        if found:
            return found
        from services.workbench.repository import WorkbenchRepository
        registered = WorkbenchRepository(jobs=repo.jobs).get_file_registration(asset_id)
        if registered:
            found = cls._read_registered_asset(template_id, asset_id, registered, records.files)
            if found:
                return found
            if registered.get("kind") != "original" or registered.get("template_id") != template_id:
                return None
        from .bundle_asset import read_bundle_asset
        return read_bundle_asset(template_id, asset_id, repo.jobs)

    @staticmethod
    def _read_registered_asset(template_id: str, asset_id: str, record: dict[str, Any], files):
        import uuid

        media_types = {
            "application/pdf": "pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
        }
        try:
            valid_ids = str(uuid.UUID(template_id)) == template_id and str(uuid.UUID(asset_id)) == asset_id
        except (ValueError, TypeError, AttributeError):
            valid_ids = False
        if (not isinstance(record, dict) or not valid_ids or record.get("id") != asset_id
                or record.get("template_id") != template_id
                or record.get("kind") not in {"blank", "generated", "layout_preview"} or record.get("status") != "READY"
                or record.get("media_type") not in media_types):
            return None
        if record.get("kind") == "generated" and (record.get("job_id") != template_id
                or record.get("audience") not in {"student", "teacher_listening"}):
            return None
        key = f"{template_id}/{asset_id}.{media_types[record['media_type']]}"
        ref = {key: record.get(key) for key in ("id", "name", "media_type", "template_id", "kind")}
        ref.update(asset_id=asset_id, filename=record["name"], storage_key=key)
        return ref, files.read(key)

    @staticmethod
    def _read_registered_blank(template_id: str, asset_id: str, record: dict[str, Any], files):
        if record.get("kind") != "blank": return None
        return TemplateService._read_registered_asset(template_id, asset_id, record, files)

    @classmethod
    def confirm(cls, template_id: str, payload: dict[str, Any], *, exam_id: str = "current") -> dict[str, Any]:
        if exam_id == "current":
            return TemplateConfirmations().confirm(template_id, payload)
        return TemplateConfirmations().confirm(template_id, payload, exam_id=exam_id)

    @classmethod
    def bind_workbench_context(cls, template_id: str, *, target_region: dict, curriculum: dict,
                               purpose: str, exam_id: str = "current") -> dict[str, Any]:
        """Freeze teacher-supplied context as a new template version before confirmation."""
        from services.curriculum.search_context import validate_search_context, validate_search_purpose
        from services.regions import validate_region
        repo = TemplateRepository()
        current = repo.get_template(template_id)
        if not current or current.get("source_kind") != "upload":
            raise ValueError("只有本会话上传的参考卷可以确认")
        target_region = validate_region(target_region)
        curriculum = validate_search_context(curriculum)
        purpose = validate_search_purpose(purpose)
        if all(current.get(key) == value for key, value in
                (("target_region", target_region), ("curriculum", curriculum), ("purpose", purpose))):
            return current
        updated = {**current, "template_version": current["template_version"] + 1,
            "target_region": target_region, "curriculum": curriculum, "purpose": purpose}
        repo.save_version(template_id, updated)
        if exam_id != "current":
            from services.api.store import store_for_exam
            store_for_exam(exam_id).invalidate_template_binding()
        return updated

    @classmethod
    def rehydrate_workbench_structure(cls, template_id: str, raw_structure: dict,
                                      *, exam_id: str) -> dict[str, Any]:
        """Reproject the session's already-parsed raw structure into current slot metadata."""
        from services.workbench.template_binding import project_structure, save_structure_version
        repo = TemplateRepository()
        current = repo.get_template(template_id)
        if not current or current.get("source_kind") != "upload":
            raise ValueError("工作区上传模板不存在")
        raw_projection, _ = project_structure(raw_structure)
        old = current.get("structure") or {}
        needs = not old.get("total_score_source")
        old_sections = {item.get("section_id"): item for item in old.get("sections", [])}
        for section in raw_projection["sections"]:
            old_sec = old_sections.get(section["section_id"]) or {}
            old_slots = old_sec.get("slots", [])
            if len(old_slots) != len(section["slots"]):
                needs = True
                break
            if any(source.get("source_kind") != prior.get("source_kind") or
                   source.get("question_type") != prior.get("question_type")
                   for source, prior in zip(section["slots"], old_slots)):
                needs = True
                break
            if not old_sec.get("item_scores_x100") and section.get("item_scores_x100"):
                needs = True
                break
        if any(item.get("blocking") for item in current.get("review_items", [])):
            needs = True
        if not needs:
            return current
        from services.template_documents.repository import TemplateDocumentRepository
        bundle = TemplateDocumentRepository(repo.jobs).get_source_bundle(template_id)
        if not isinstance(bundle, dict):
            raise ValueError("已解析原卷的安全来源包不存在，不能重建模板投影")
        updated = save_structure_version(template_id, raw_structure, bundle, invalidate_current=False)
        from services.api.store import store_for_exam
        store_for_exam(exam_id).invalidate_template_binding()
        return updated

    @classmethod
    def apply_workbench_kind_mappings(cls, template_id: str, mappings: list[dict], *, authorized_by: str,
                                     exam_id: str = "current"):
        from services.workbench.template_binding import apply_template_kind_mappings
        if not isinstance(authorized_by, str) or not authorized_by:
            raise ValueError("题型调整缺少教师授权消息")
        repo = TemplateRepository()
        current = repo.get_template(template_id)
        if not current or current.get("source_kind") != "upload":
            raise ValueError("工作区参考卷模板不存在")
        structure = apply_template_kind_mappings(current["structure"], mappings)
        if structure == current["structure"]:
            return current
        updated = {**current, "template_version": current["template_version"] + 1,
            "structure_version": current["structure_version"] + 1, "structure": structure,
            "review_items": structure["review_items"],
            "source_kind_adaptations": structure.get("source_kind_adaptations", []),
            "candidate_eligible": False}
        updated["parse_warnings"] = [item["message"] for item in updated["review_items"]]
        repo.save_version(template_id, updated)
        if exam_id != "current":
            from services.api.store import store_for_exam
            store_for_exam(exam_id).invalidate_template_binding()
        return updated

    @classmethod
    def get_for_generation(cls, confirmed_template: dict[str, Any], *, region: dict[str, Any],
                           curriculum: dict[str, Any], purpose: str, exam_id: str = "current") -> dict[str, Any]:
        args = {"region": region, "curriculum": curriculum, "purpose": purpose}
        if exam_id != "current":
            args["exam_id"] = exam_id
        return get_for_generation(TemplateRepository(), confirmed_template, **args)

    @classmethod
    def get_reference_text_for_originality(cls, confirmation_id: str) -> str:
        return get_reference_text_for_originality(confirmation_id)
