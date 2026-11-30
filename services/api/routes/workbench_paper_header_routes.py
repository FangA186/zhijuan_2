"""Explicit 命题人 selection for the frozen draft header (no model, no XML input)."""
from typing import Literal
from fastapi import APIRouter, Depends, Header
from pydantic import Field
from .exam_activity_routes import local_teacher
from .workbench_draft_routes import ModeRequest, _call, _key
from services.draft_first.repository import DraftRepository

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class PaperHeaderRequest(ModeRequest):
    mode: Literal['source', 'custom', 'blank']
    name: str | None = Field(default=None, max_length=80)


@router.post('/sessions/{sid}/paper-header')
def save_paper_header(sid: str, body: PaperHeaderRequest,
                      key: str | None = Header(None, alias='Idempotency-Key')):
    _call(lambda: DraftRepository().save_paper_header(
        sid, body.target_version, _key(key), body.mode, body.name))
    return DraftRepository().paper(sid)
