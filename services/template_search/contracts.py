"""HTTP contracts for durable teacher-selected reference templates."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CurriculumSnapshot(StrictModel):
    textbook_id: str = Field(min_length=1, max_length=160)
    subject: str = Field(min_length=1, max_length=40)
    grade: str = Field(min_length=1, max_length=40)
    volume: str = Field(min_length=1, max_length=40)


class RegionSnapshot(StrictModel):
    province_code: str = Field(pattern=r"^\d{6}$")
    city_code: str = Field(pattern=r"^\d{6}$")
    data_version: str = Field(min_length=1, max_length=80)


class TemplateFile(StrictModel):
    filename: str = Field(min_length=1, max_length=240)
    content_base64: str = Field(min_length=1)


class TemplateUploadRequest(StrictModel):
    files: list[TemplateFile] = Field(min_length=1, max_length=10)
    target_region: RegionSnapshot
    source_region: RegionSnapshot | None = None
    curriculum: CurriculumSnapshot
    purpose: str = Field(min_length=1, max_length=120)


class TemplateSearchRequest(StrictModel):
    curriculum: CurriculumSnapshot
    target_region: RegionSnapshot
    purpose: str = Field(min_length=1, max_length=120)
    prompt: str = Field(default="", max_length=1000)


class CorrectionSlot(StrictModel):
    slot_id: str = Field(min_length=1, max_length=100)
    order: StrictInt = Field(gt=0, le=200)
    question_type: Literal["single_choice", "multiple_choice", "true_false", "fill_blank", "solution", "short_answer", "essay"]
    score_x100: StrictInt = Field(gt=0, le=1000000)
    material_group_id: str | None = Field(default=None, max_length=100)


class CorrectionSection(StrictModel):
    section_id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=240)
    count: StrictInt = Field(gt=0, le=200)
    item_scores_x100: list[StrictInt] = Field(min_length=1, max_length=200)
    slots: list[CorrectionSlot] | None = None


class CorrectedStructure(StrictModel):
    title: str = Field(min_length=1, max_length=240)
    duration_minutes: StrictInt | None = Field(default=None, gt=0, le=600)
    total_score_x100: StrictInt = Field(gt=0, le=1000000)
    sections: list[CorrectionSection] = Field(min_length=1, max_length=80)


class TemplateCorrections(StrictModel):
    structure: CorrectedStructure


class TemplateConfirmRequest(StrictModel):
    template_version: int = Field(ge=1)
    structure_version: int = Field(ge=1)
    target_region: RegionSnapshot
    corrections: TemplateCorrections | None = None
    acknowledge_region_difference: bool = False
    source_completeness_acknowledged: bool = False
