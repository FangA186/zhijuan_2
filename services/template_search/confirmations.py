"""Teacher confirmation, current-selection restore, and safe generation projection."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from services.regions import validate_region
from .repository import TemplateRepository

_FIXABLE = {"SECTION_COUNT_UNKNOWN", "SECTION_SCORES_UNKNOWN", "TOTAL_SCORE_CONFLICT",
            "QUESTION_COUNT_COVERAGE_CONFLICT", "QUESTION_SCORE_COVERAGE_CONFLICT", "MATERIAL_SUBSLOTS_UNKNOWN"}


class TemplateConflict(RuntimeError):
    pass


class TemplateUnconfirmable(ValueError):
    pass


class TemplateConfirmations:
    def __init__(self, repository: TemplateRepository | None = None):
        self.repository = repository or TemplateRepository()

    def current_selection(self, exam_id: str = "current") -> dict[str, Any] | None:
        return self.repository.get_current_selection(exam_id)

    def confirm(self, template_id: str, payload: dict[str, Any], *, exam_id: str = "current") -> dict[str, Any]:
        snapshot = self.repository.get_template(template_id, payload["template_version"])
        current = self.repository.get_template(template_id)
        if not snapshot or not current or current["template_version"] != payload["template_version"]:
            raise TemplateConflict("模板版本已变化，请重新加载")
        if snapshot["structure_version"] != payload["structure_version"]:
            raise TemplateConflict("模板结构版本已变化，请重新核对")
        from .policy import require_uploaded_reference
        require_uploaded_reference(snapshot)
        region = validate_region(payload["target_region"])
        if region != snapshot["target_region"]:
            raise TemplateConflict("模板目标地区与当前选择不一致")
        if snapshot["source_kind"] == "search" and not snapshot["candidate_eligible"]:
            raise TemplateUnconfirmable("搜索结果来源地区未知或跨省，不能确认")
        difference = bool(snapshot["source_region"] and snapshot["source_region"]["city_code"] != region["city_code"])
        if difference and not payload.get("acknowledge_region_difference"):
            raise TemplateUnconfirmable("原卷来源地区与本次目标地区不同，需先确认地区差异")
        evidence = snapshot["completeness_evidence"]
        if not snapshot["complete"] or not evidence["source_complete"]:
            raise TemplateUnconfirmable("原卷存在可检测缺页或文件内容不完整，无法确认")
        if evidence["manual_check_required"] and not payload.get("source_completeness_acknowledged"):
            raise TemplateUnconfirmable("请先检查完整原卷预览并确认页数完整")
        corrected = deepcopy(snapshot)
        # Older upload snapshots predate correction metadata; no correction starts at zero.
        corrected.setdefault("corrections_version", 0)
        corrections = payload.get("corrections")
        save_corrected_version = False
        if corrections:
            corrected["structure"] = self._apply_corrections(snapshot["structure"], corrections["structure"])
            corrected["template_version"] += 1
            corrected["structure_version"] += 1
            corrected["corrections_version"] += 1
            save_corrected_version = True
            corrected["review_items"] = [item for item in corrected["review_items"] if item["code"] not in _FIXABLE]
        # DEV-032：按用户要求，待核对标记仅提示，不拒绝模板确认。
        # blocking = [item for item in corrected["review_items"] if item.get("blocking")]
        # if blocking:
        #     raise TemplateUnconfirmable("题数、逐题分值或材料子题仍有待核对项")
        if not corrected["structure"]["sections"] or not corrected["structure"]["total_score_x100"]:
            raise TemplateUnconfirmable("试卷结构信息不足，不能确认")
        if save_corrected_version:
            self.repository.save_version(template_id, corrected)
        confirmation = {"confirmation_id": str(uuid4()), "template_id": template_id,
            "template_version": corrected["template_version"], "structure_version": corrected["structure_version"],
            "target_region": region, "source_region": corrected["source_region"],
            "curriculum": corrected["curriculum"], "purpose": corrected["purpose"],
            "corrections_version": corrected["corrections_version"], "corrections": corrections or {},
            "acknowledge_region_difference": bool(payload.get("acknowledge_region_difference")),
            "source_completeness_acknowledged": bool(payload.get("source_completeness_acknowledged")),
            "confirmed_at": datetime.now(timezone.utc).isoformat()}
        if exam_id == "current":
            self.repository.create_confirmation(confirmation)
        else:
            self.repository.create_confirmation(confirmation, exam_id=exam_id)
        corrected["confirmation_id"] = confirmation["confirmation_id"]
        return {key: confirmation[key] for key in ("confirmation_id", "template_id", "template_version",
            "structure_version", "target_region", "source_region", "corrections_version", "confirmed_at",
            "acknowledge_region_difference", "source_completeness_acknowledged")}

    @staticmethod
    def _apply_corrections(structure: dict[str, Any], correction: dict[str, Any]) -> dict[str, Any]:
        result = deepcopy(structure)
        supplied = correction["sections"]
        original = result["sections"]
        if [item["section_id"] for item in supplied] != [item["section_id"] for item in original]:
            raise ValueError("修正必须保留原卷大题顺序与数量")
        total = 0
        for section, patch in zip(original, supplied):
            scores = patch["item_scores_x100"]
            if patch["count"] != len(scores) or any(score <= 0 for score in scores):
                raise ValueError(f"{patch['section_id']} 的题数与逐题分值不匹配")
            section.update(title=patch["title"].strip(), count=patch["count"], count_source="teacher",
                item_scores_x100=scores, scores_source="teacher", total_score_x100=sum(scores))
            slots = patch.get("slots")
            if section["question_type"] == "material_group":
                if not slots or len(slots) != patch["count"]:
                    raise ValueError(f"{patch['section_id']} 必须逐题填写共享材料子题")
                if [slot["order"] for slot in slots] != list(range(1, patch["count"] + 1)):
                    raise ValueError(f"{patch['section_id']} 子题顺序无效")
                if [slot["score_x100"] for slot in slots] != scores:
                    raise ValueError(f"{patch['section_id']} 子题分值与大题分值不一致")
                ids = [f"{section['section_id']}:slot:{index}" for index in range(1, patch["count"] + 1)]
                if [slot["slot_id"] for slot in slots] != ids:
                    raise ValueError(f"{patch['section_id']} 子题编号无效")
                group_prefix = f"mg_{section['section_id']}_"
                groups: dict[str, list[str]] = {}
                for slot in slots:
                    group_id = slot.get("material_group_id")
                    suffix = group_id[len(group_prefix):] if isinstance(group_id, str) and group_id.startswith(group_prefix) else ""
                    if not suffix.isdigit() or int(suffix) < 1:
                        raise ValueError("共享材料子题必须绑定本大题内的材料组")
                    groups.setdefault(group_id, []).append(slot["slot_id"])
                section["slots"] = slots
                group_numbers = sorted(int(group_id[len(group_prefix):]) for group_id in groups)
                if group_numbers != list(range(1, len(groups) + 1)):
                    raise ValueError("材料组编号必须从1开始连续")
                section["material_groups"] = [{"group_id": group_id, "slot_ids": group_slots}
                    for group_id, group_slots in groups.items()]
            else:
                if slots is not None and len(slots) != patch["count"]:
                    raise ValueError(f"{patch['section_id']} 子题数量不匹配")
                section["slots"] = slots or [{"slot_id": f"{section['section_id']}:slot:{index}",
                    "order": index, "question_type": section["question_type"], "score_x100": score,
                    "material_group_id": None} for index, score in enumerate(scores, 1)]
                if [slot["score_x100"] for slot in section["slots"]] != scores:
                    raise ValueError(f"{patch['section_id']} 子题分值与分值组不一致")
                section["material_groups"] = []
            total += section["total_score_x100"]
        if correction["total_score_x100"] != total:
            raise ValueError("总分不等于逐题分值合计")
        result.update(title=correction["title"].strip(), title_source="teacher",
            duration_minutes=correction["duration_minutes"],
            duration_source="teacher" if correction["duration_minutes"] else result["duration_source"],
            total_score_x100=total, total_score_source="teacher")
        return result

    def get_for_generation(self, confirmed_template: dict[str, Any], *, region: dict[str, Any],
                           curriculum: dict[str, Any], purpose: str) -> dict[str, Any]:
        from .generation import get_for_generation
        return get_for_generation(self.repository, confirmed_template, region=region,
                                  curriculum=curriculum, purpose=purpose)
