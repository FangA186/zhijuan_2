"""Teacher guidance submission endpoint for conversational workbench."""
from __future__ import annotations

from typing import Any, Dict
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.guidance_submission import submit_guidance_values
from services.workbench.snapshot import snapshot as _snapshot

router = APIRouter(prefix="/v1/workbench", dependencies=[Depends(local_teacher)])


class GuidanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_version: int = Field(ge=1)
    values: Dict[str, Any] = Field(default_factory=dict)
    confirm_and_continue: bool = True
    acknowledge_source_completeness: bool = False


@router.post("/sessions/{session_id}/guidance")
def submit_guidance(session_id: str, body: GuidanceRequest,
                    idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    if not idempotency_key or len(idempotency_key) > 200:
        raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    submit_guidance_values(
        session_id=session_id,
        target_version=body.target_version,
        values=body.values,
        confirm_and_continue=body.confirm_and_continue,
        acknowledge_source=body.acknowledge_source_completeness,
        idempotency_key=idempotency_key,
    )
    return _snapshot(session_id)
