"""ExamSpec domain service for requirement and specification management."""
from __future__ import annotations
from typing import Any
from ..api.store import store, store_for_exam
from .spec_validation import validate_spec
from .spec_validation import VALIDATOR


UI_FIELDS = frozenset({"textbook_cover", "english_config"})

class SpecService:
    @staticmethod
    def get_spec(exam_id: str = 'current') -> dict[str, Any]:
        return (store if exam_id == "current" else store_for_exam(exam_id)).get_spec()

    @staticmethod
    def update_spec(spec: dict[str, Any], exam_id: str = 'current', expected_revision: int | None = None) -> dict[str, Any]:
        canonical_fields = VALIDATOR.schema["properties"]
        unexpected = set(spec) - set(canonical_fields) - UI_FIELDS
        if unexpected:
            raise ValueError(f"unknown specification fields: {', '.join(sorted(unexpected))}")
        canonical = {key: value for key, value in spec.items() if key in canonical_fields}
        canonical.setdefault("multiple_choice_partial_score_x100", 0)
        if isinstance(canonical.get('additional_prompt'), str):
            if len(canonical['additional_prompt']) > 4000:
                raise ValueError('additional_prompt: 最多4000字符')
            canonical['additional_prompt'] = canonical['additional_prompt'].strip()
        sidecar = {key: value for key, value in spec.items() if key in UI_FIELDS}
        # 词表页上传/选择已关闭：英语规格不再冻结教材词汇约束。
        # 词汇难度按年级控制并在生成结果中标记人工复核，绝不声称已匹配教材词表。
        canonical.pop("english_constraints", None)
        validate_spec(canonical, require_scope_confirmation=True)
        state = store if exam_id == "current" else store_for_exam(exam_id)
        return state.update_spec(canonical, sidecar=sidecar, expected_revision=expected_revision)
