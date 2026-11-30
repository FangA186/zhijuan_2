"""Strict request models for workbench layout transitions."""
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class PrepareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    template_id: str = Field(min_length=1, max_length=100)


class LockRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    version: int = Field(ge=1)
    layout_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    question_bindings: list[dict] = Field(default_factory=list, max_length=200)
    header_bindings: list[dict] = Field(default_factory=list, max_length=40)
    material_group_bindings: list[dict] = Field(default_factory=list, max_length=40)
    fidelity_policy: Literal['exact_layout_v1', 'major_layout_v1'] = 'major_layout_v1'


class CandidateBox(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)


class CandidateElement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=200)
    role: str = Field(pattern=r"^(question|answer_space|fixed|column|excluded|unknown)$")
    question_ref: str | None = Field(None, max_length=200)
    bbox_normalized: CandidateBox | None = None
    handwriting_status: str = Field(default="unknown", pattern=r"^(unknown|print|handwritten|mixed|not_applicable)$")
    exclude_reason: str | None = Field(None, max_length=120)


class CandidatePage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(ge=1)
    page_order: int = Field(ge=1, le=100)
    paper: str = Field(pattern=r"^(A3_LANDSCAPE|A3_PORTRAIT|A4_LANDSCAPE|A4_PORTRAIT|ORIGINAL_RATIO|CUSTOM_MEASURED)$")
    columns: int = Field(ge=1, le=3)
    physical_width_mm: float | None = Field(None, ge=70, le=1000)
    physical_height_mm: float | None = Field(None, ge=70, le=1000)
    physical_page_group: str | None = Field(None, max_length=80)
    paper_evidence: str | None = Field(None, pattern=r"^(identified_standard|measured_ruler|source_specification)$")
    elements: list[CandidateElement] = Field(default_factory=list, max_length=500)
    physical_page_group: str | None = Field(None, max_length=80)
    paper_evidence: str | None = Field(None, pattern=r"^(identified_standard|measured_ruler|source_specification)$")
    elements: list[CandidateElement] = Field(default_factory=list, max_length=500)


class CandidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    version: int = Field(ge=1)
    layout_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    pages: list[CandidatePage] = Field(min_length=1, max_length=100)


class RenderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    version: int = Field(ge=1)
    layout_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class AdaptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    layout_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
