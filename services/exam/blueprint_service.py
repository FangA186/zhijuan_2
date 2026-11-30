"""Blueprint service binding plans to the current canonical specification."""
from __future__ import annotations
from typing import Any

from ..api.store import store, store_for_exam
from .template_generation import generation_template


class BlueprintService:
    @staticmethod
    def get_blueprint(exam_id: str = "current") -> dict[str, Any]:
        return (store if exam_id == "current" else store_for_exam(exam_id)).get_blueprint()

    @staticmethod
    def generate_blueprint(exam_id: str = "current", spec_override: dict[str, Any] | None = None, expected_revision: int | None = None) -> dict[str, Any]:
        raise ValueError('规则预览已停用，请通过 planning-jobs 调用规划 Agent')

    @staticmethod
    def confirm_blueprint(plan_id: str, exam_id: str = "current", expected_revision: int | None = None) -> dict[str, Any]:
        state = store if exam_id == "current" else store_for_exam(exam_id)
        current = state.get_blueprint()
        spec = state.get_canonical_spec()
        template_context = generation_template(spec) if exam_id == "current" else generation_template(spec, exam_id=exam_id)
        if current.get("template_snapshot") != template_context:
            raise ValueError("已确认模板或结构已变化，旧规划不能确认")
        return state.confirm_blueprint(plan_id, expected_revision)

    @staticmethod
    def update_slot(slot_id: str, slot_data: dict[str, Any], exam_id: str = "current") -> dict[str, Any]:
        raise ValueError("Plan slots are immutable; update the specification and regenerate the plan")
