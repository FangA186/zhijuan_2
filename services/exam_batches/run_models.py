"""Pydantic request models for phase-2 batch run execution, cancellation and retry."""
from pydantic import BaseModel, ConfigDict, Field, StrictBool

DEFAULT_BATCH_BUDGET_TOKENS = 200_000


class StartBatchRunRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    expected_manifest_revision: int = Field(ge=1)
    budget_tokens_limit: int = Field(default=DEFAULT_BATCH_BUDGET_TOKENS, ge=1000, le=50_000_000)
    authorize_model: StrictBool
    confirmation_nonce: str | None = Field(default=None, min_length=1, max_length=128)
    reopen: StrictBool = False


class CancelBatchRunRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    reason: str | None = Field(default=None, max_length=300)


class RetryBatchItemRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    authorize_model: StrictBool
    extra_budget_tokens: int = Field(default=0, ge=0, le=50_000_000)
