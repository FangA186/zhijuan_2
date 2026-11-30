"""Strict backwards-compatible workbench transport bodies."""
from services.upload_limits import MAX_BASE64_CHARACTERS
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, model_validator
from services.workbench.file_references import reference_selection


class MessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: str = Field(min_length=1, max_length=200)
    target_version: int = Field(ge=1)
    text: str = Field(min_length=1, max_length=8000)
    role: str = Field(max_length=40)
    referenced_file_ids: list[StrictStr] = Field(default_factory=list, max_length=10)

    @model_validator(mode='after')
    def validate_reference_ids(self):
        reference_selection(self.referenced_file_ids)
        return self


class UploadFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=180)
    content_base64: str = Field(min_length=1, max_length=MAX_BASE64_CHARACTERS)


class UploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    files: list[UploadFile] = Field(min_length=1, max_length=10)
    text: str = Field(default="", max_length=8000)
    referenced_file_ids: list[StrictStr] = Field(default_factory=list, max_length=10)
    referenced_upload_indexes: list[StrictInt] = Field(default_factory=list, max_length=10)

    structure_upload_indexes: list[StrictInt] | None = Field(default=None, max_length=10)

    @model_validator(mode='after')
    def validate_reference_count(self):
        reference_selection(self.referenced_file_ids, self.referenced_upload_indexes, upload_count=len(self.files))
        if self.structure_upload_indexes is not None:
            from services.workbench.upload_source_purposes import structure_indexes
            structure_indexes(self.structure_upload_indexes, len(self.files))
        return self


class UndoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command_id: str = Field(min_length=1, max_length=200)
    target_version: int = Field(ge=1)




class ListeningAudioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    generation_job_id: str = Field(min_length=1, max_length=64)
    rate_profile: str = Field(default="normal", max_length=20)
    voices: dict[str, str] = Field(default_factory=dict)
    rates: dict[str, str] = Field(default_factory=dict)
    include_trial_dialog: bool = Field(default=False)
    item_first_repeat: bool = Field(default=False)
    read_counts: dict[str, int] = Field(default_factory=dict)
    item_texts: dict[str, list[dict]] = Field(default_factory=dict)
    narration: dict = Field(default_factory=dict)


class SessionNameRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    target_version: StrictInt = Field(ge=1)
    title: StrictStr = Field(min_length=1, max_length=100)
