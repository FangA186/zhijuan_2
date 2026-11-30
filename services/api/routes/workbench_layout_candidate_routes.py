"""Teacher-authored page, region, and handwriting corrections for candidates."""
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import Response
from copy import deepcopy
import hashlib
from services.api.routes.exam_activity_routes import local_teacher
from services.template_search.storage import TemplateFileStore
from services.workbench.layout_candidate_review import apply_candidate_review, versioned_candidate
from services.workbench.layout_jobs import LayoutJobRepository
from services.workbench.layout_workflow import request_hash
from services.workbench.repository import WorkbenchRepository
from .workbench_layout_models import CandidateRequest

router = APIRouter(prefix="/v1/workbench/sessions", dependencies=[Depends(local_teacher)])


@router.get("/{session_id}/reference-layout/preview/{asset_id}")
def read_preview(session_id: str, asset_id: str):
    from uuid import UUID
    try:
        if str(UUID(asset_id)) != asset_id: raise ValueError("bad asset id")
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(404, "预览文件不存在") from exc
    data = WorkbenchRepository().get(session_id)
    record = (data or {}).get("state", {}).get("reference_layout") or {}
    if (not data or record.get("preview_asset_id") != asset_id or not record.get("template_id")
            or not record.get("source_sha256")):
        raise HTTPException(404, "预览文件不存在")
    try:
        if str(UUID(record["template_id"])) != record["template_id"]: raise ValueError("bad template id")
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(404, "预览文件不存在") from exc
    try:
        content = TemplateFileStore().read(f"{record['template_id']}/{asset_id}.pdf")
    except OSError as exc:
        raise HTTPException(404, "预览文件不存在") from exc
    if hashlib.sha256(content).hexdigest() != record.get("preview_asset_sha256"):
        raise HTTPException(404, "预览文件不存在")
    return Response(content, media_type="application/pdf", headers={
        "Content-Disposition": "inline", "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff"})


@router.post("/{session_id}/reference-layout/candidate")
def update_candidate(session_id: str, body: CandidateRequest,
                     key: str | None = Header(None, alias="Idempotency-Key")):
    if not key or len(key) > 200: raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    data = WorkbenchRepository().get(session_id)
    if not data: raise HTTPException(404, "工作会话不存在")
    current = data["state"].get("reference_layout") or {}
    digest = request_hash(body.dict())
    previous = (current.get("layout_idempotency") or {}).get("candidate") or {}
    if previous.get("key") == key:
        if previous.get("hash") != digest: raise HTTPException(422, "Idempotency-Key 已用于不同候选修订")
        return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)
    if data["version"] != body.target_version: raise HTTPException(409, "工作会话版本已变化")
    if (current.get("status") not in {"REVIEW_REQUIRED", "STALE", "LOCKED"} or current.get("source_sha256") != body.source_sha256
            or current.get("version") != body.version or current.get("layout_hash") != body.layout_hash):
        raise HTTPException(409, "原件或候选版式已变化")
    try:
        layouts = [page.model_dump() for page in body.pages]
        layout_pages = apply_candidate_review(current, layouts, body.source_sha256)
        changed = versioned_candidate(current, layout_pages)
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    changed["candidate_page_setup"] = [{key: page.get(key) for key in
        ("page", "page_order", "paper", "columns", "physical_page_group", "paper_evidence",
         "physical_width_mm", "physical_height_mm")} | {
        "status": "TEACHER_MEASURED" if page.get("paper_evidence") else "UNCONFIRMED_CANDIDATE"}
        for page in layouts]
    uncalibrated = any(not page.get("page_size_pt") for page in layout_pages)
    changed["preview_scale"] = "source_pixels_unscaled" if uncalibrated else "source_document_dimensions"
    changed["candidate_note"] = "已逐项记录区域分类、位置与批注处置；无纸张尺寸实测依据的页面仍不能锁定。"
    changed["preview_page_source_ids"] = [(page.get("source_page") or {}).get("asset_id")
        for page in changed["layout"]["pages"]]
    changed["layout_idempotency"] = {**(current.get("layout_idempotency") or {}),
        "candidate": {"key": key, "hash": digest}}
    from services.workbench.reference_layout_preview import preview_layout
    preview_layout_record, _ = preview_layout({"pages": deepcopy(changed["layout"]["pages"])})
    preview = dict(changed, layout=preview_layout_record)
    qrefs = {element.get("question_ref") for page in preview_layout_record.get("pages", []) for element in page.get("elements", [])
        if element.get("role") == "question" and element.get("question_ref")}
    try:
        from services.workbench.reference_layout_renderer import LayoutRenderError, render_reference_template
        _, pdf, report = render_reference_template(preview,
            {"questions": [{"id": ref, "text": "〔待填题目〕"} for ref in sorted(qrefs)], "fields": {},
             "require_complete_fields": False}, preview=True, preview_mode="source_restore")
        ref = TemplateFileStore().save(current["template_id"], "参考版式候选预览.pdf", pdf)
        changed.update(preview_asset_id=ref["asset_id"], preview_asset_sha256=ref["sha256"], preview_report=report)
    except LayoutRenderError as exc:
        changed["preview_report"] = exc.fit_report
    if not LayoutJobRepository().update_session_layout(session_id, current["template_id"], body.source_sha256,
            changed, expected_version=body.target_version): raise HTTPException(409, "工作会话或原件来源已变化")
    return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)
