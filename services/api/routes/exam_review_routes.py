from __future__ import annotations
import os
from typing import Any
from fastapi import APIRouter, HTTPException
from services.exam import QuestionService
from ..store import store

router = APIRouter()


@router.get("/current/validation")
@router.get("/{exam_id}/validation")
def get_validation(exam_id: str = "current"):
    return QuestionService.get_validation(exam_id)


@router.get("/current/adjudications")
@router.get("/{exam_id}/adjudications")
def get_adjudications(exam_id: str = "current"):
    return store.get_adjudications()


@router.post("/current/adjudications")
@router.post("/{exam_id}/adjudications")
def submit_adjudication(record: dict[str, Any], exam_id: str = "current"):
    if os.getenv('DATABASE_URL'):
        raise HTTPException(status_code=501,
            detail='受信版本审批尚未实现；不能提交或复用旧版本裁决。')
    store.submit_adjudication(record)
    return {"status": "SIMULATED", "message": "本地模拟裁决，不构成受信审批。"}

