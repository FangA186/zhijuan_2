"""Editable TemplateDocument v2 endpoints with ETag concurrency control."""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from services.api.routes.exam_activity_routes import local_teacher
from services.template_documents.contracts import DocumentError
from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import DraftConflict, TemplateDocumentRepository
from services.template_documents.service import TemplateDocumentService
from services.template_documents.validation import DocumentUnconfirmable
from services.template_documents.reconciliation import reconcile_template_parse_job

router = APIRouter(prefix="/v1/exams", dependencies=[Depends(local_teacher)])
_VERSION = re.compile(r'^"([0-9]+)"$')


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    draft_version: int = Field(ge=1)
    document: dict[str, Any]


class ReparseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_draft_version: int = Field(ge=0)


class AdoptParseProposalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    draft_version: int = Field(ge=1)


class ConfirmV2Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    draft_version: int = Field(ge=1)
    target_region: dict[str, Any]
    source_completeness_acknowledged: bool = False
    acknowledge_region_difference: bool = False


def _service():
    return TemplateDocumentService()


def _required_etag(value):
    if value is None:
        raise HTTPException(412, "If-Match header is required")
    match = _VERSION.fullmatch(value)
    if not match:
        raise HTTPException(412, "If-Match must contain the quoted draft version")
    return int(match.group(1))


def _invoke(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except DraftConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except (DocumentUnconfirmable, DocumentError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, "模板不存在") from exc
    except Exception as exc:
        raise HTTPException(503, "模板文档服务暂不可用") from exc


@router.get("/template-documents/{template_id}/draft")
def get_draft(template_id: str, response: Response):
    result = _invoke(_service().get_draft, template_id)
    if result is None:
        raise HTTPException(404, "模板草稿不存在")
    response.headers["ETag"] = f'"{result["draft_version"]}"'
    return result


@router.put("/template-documents/{template_id}/draft")
def save_draft(template_id: str, payload: DraftRequest, response: Response,
               if_match: str | None = Header(None, alias="If-Match")):
    expected = _required_etag(if_match)
    if payload.draft_version != expected:
        raise HTTPException(412, "body draft_version must match If-Match")
    result = _invoke(_service().save_draft, template_id, expected, payload.document)
    if result is None:
        raise HTTPException(404, "模板草稿不存在")
    response.headers["ETag"] = f'"{result["draft_version"]}"'
    return result


@router.get("/templates/{template_id}/answers")
def get_answers(template_id: str, draft_version: int, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    result = _invoke(_service().answers, template_id, draft_version)
    if result is None:
        raise HTTPException(404, "教师答案不存在")
    return result


@router.get("/template-parse/jobs/{job_id}")
def get_parse_job(job_id: str):
    job = ParseJobRepository().get(job_id)
    if not job:
        raise HTTPException(404, "解析任务不存在")
    return _public_parse_job(job)


@router.get("/templates/{template_id}/template-parse/jobs/latest")
def get_latest_template_parse_job(template_id: str):
    job = ParseJobRepository().latest_for_template(template_id)
    if not job:
        raise HTTPException(404, "模板没有全文解析任务")
    return _public_parse_job(job)


def _public_parse_job(job):
    public = {key: job.get(key) for key in ("job_id", "template_id", "status", "stage", "version", "created_at",
        "updated_at", "base_draft_version", "output_draft_version", "chunk_index", "chunk_count", "error",
        "error_code", "usage_status", "result_discarded", "proposal_available", "planned_calls",
        "max_calls", "reconcile_attempts", "reconcile_auto_poll", "next_reconcile_at")}
    return public | {"usage": job.get("usage_runs", [])}


@router.post("/template-parse/jobs/{job_id}/adopt")
def adopt_parse_proposal(job_id: str, payload: AdoptParseProposalRequest, response: Response,
                         if_match: str | None = Header(None, alias="If-Match")):
    expected = _required_etag(if_match)
    if payload.draft_version != expected:
        raise HTTPException(412, "body draft_version must match If-Match")
    result = _invoke(_service().adopt_parse_proposal, job_id, expected)
    if result is None:
        raise HTTPException(404, "解析结果或草稿不存在")
    response.headers["ETag"] = f'"{result["draft_version"]}"'
    return result


@router.post("/template-parse/jobs/{job_id}/cancel")
def cancel_parse_job(job_id: str):
    job = ParseJobRepository().cancel(job_id)
    if not job:
        raise HTTPException(404, "解析任务不存在")
    return {key: job.get(key) for key in ("job_id", "template_id", "status", "stage", "version", "stop_requested", "error")}


@router.post("/template-parse/jobs/{job_id}/reconcile")
def recheck_parse_job(job_id: str):
    job = _invoke(reconcile_template_parse_job, job_id, timeout=5, force=True)
    if not job:
        raise HTTPException(404, "解析任务不存在")
    return _public_parse_job(job)


@router.post("/templates/{template_id}/reparse", status_code=202)
def reparse(template_id: str, payload: ReparseRequest,
            idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    if not idempotency_key:
        raise HTTPException(412, "Idempotency-Key header is required")
    return _invoke(_service().reparse, template_id, payload.base_draft_version, idempotency_key)
