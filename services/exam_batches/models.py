"""Pydantic request contracts and field-level override policies for batch manifests."""
import os
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

BATCH_MODES = ('parallel_ab', 'unit_series', 'mixed_groups')
PARALLEL_LOCKED_FIELDS = frozenset({
    'duration_minutes',
    'purpose',
    'difficulty_level',
    'difficulty_distribution',
    'target_total_score_x100',
})
PARALLEL_OVERRIDABLE_FIELDS = frozenset({'row_requirements'})
UNIT_OVERRIDABLE_FIELDS = PARALLEL_LOCKED_FIELDS | {'row_requirements'}


def max_papers_limit() -> int:
    raw = os.getenv('BATCH_MAX_PAPERS', '12')
    try:
        parsed = int(raw)
    except ValueError:
        return 12
    return max(2, min(parsed, 50))


class ManifestRowInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    row_id: str | None = Field(default=None, max_length=64)
    group_id: str | None = Field(default=None, max_length=64)
    group_mode: Literal['single', 'parallel', 'unit_series'] | None = None
    title: str = Field(min_length=1, max_length=100)
    variant_label: str | None = Field(default=None, max_length=16)
    scope_node_ids: list[str] = Field(default_factory=list, max_length=500)
    curriculum_selection: dict | None = None
    reference_file: dict | None = None
    overrides: dict = Field(default_factory=dict)

    @field_validator('title')
    @classmethod
    def validate_title(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError('每张试卷均须填写非空卷名')
        return clean


class SaveBatchManifestRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    expected_manifest_revision: int = Field(ge=0)
    mode: Literal['parallel_ab', 'unit_series', 'mixed_groups']
    common_values: dict
    rows: list[ManifestRowInput] = Field(min_length=1)


class ClearBatchManifestRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    expected_manifest_revision: int = Field(ge=0)
