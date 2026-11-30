"""Versioned reference-layout review, lock, and render API."""
from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, Header, HTTPException

from services.api.repositories import PostgresJobRepository
from services.api.routes.exam_activity_routes import local_teacher
from services.template_documents.repository import TemplateDocumentRepository
from services.template_search.storage import TemplateFileStore
from services.workbench.layout_jobs import LayoutJobRepository
from services.workbench.layout_workflow import assert_lockable, assert_structure_bindings, binding_hash, request_hash
from .workbench_layout_models import AdaptRequest, LockRequest, PrepareRequest, RenderRequest
from services.workbench.repository import WorkbenchConflict, WorkbenchRepository

router = APIRouter(prefix="/v1/workbench/sessions", dependencies=[Depends(local_teacher)])


def _assets(template_id):
    bundle = TemplateDocumentRepository().get_source_bundle(template_id)
    assets = [a for a in (bundle or {}).get("assets", []) if a.get("role") == "original"]
    if not assets: raise HTTPException(409, "原件预处理包中没有来源文件")
    digest = hashlib.sha256("\n".join(f"{a['asset_id']}:{a['sha256']}" for a in assets).encode()).hexdigest()
    return bundle, assets, digest


def _replay(record, action, key, digest):
    entry = (record.get("layout_idempotency") or {}).get(action) or {}
    if entry.get("key") != key: return False
    if entry.get("hash") != digest: raise HTTPException(422, "Idempotency-Key 已用于不同版式请求")
    return True


def _remember(record, action, key, digest):
    values = dict(record.get("layout_idempotency") or {})
    values[action] = {"key": key, "hash": digest}
    return dict(record, layout_idempotency=values)


@router.post("/{session_id}/reference-layout/prepare")
def prepare(session_id: str, body: PrepareRequest,
            key: str | None = Header(None, alias="Idempotency-Key")):
    if not key or len(key) > 200: raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    repo = WorkbenchRepository(); data = repo.get(session_id)
    if not data: raise HTTPException(404, "工作会话不存在")
    linked = {f.get("template_id") for f in data["files"] if f.get("kind") == "original"}
    if body.template_id not in linked: raise HTTPException(404, "原件模板不属于当前会话")
    _, _, source_hash = _assets(body.template_id)
    current = data["state"].get("reference_layout") or {}
    from services.reference_layout.assemble import EXTRACTION_VERSION
    reusable = (current.get('status') == 'LOCKED' or current.get('job_status') in {'QUEUED','RUNNING'}
                or current.get('extractor_version') == EXTRACTION_VERSION)
    if reusable and current.get("template_id") == body.template_id and current.get("source_sha256") == source_hash and current.get("job_status") != "FAILED":
        return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)
    jobs = LayoutJobRepository()
    try:
        job = jobs.admit(session_id, body.template_id, source_hash, key, body.target_version)
        if not job: raise HTTPException(404, "工作会话不存在")
    except WorkbenchConflict as exc: raise HTTPException(409, str(exc)) from exc
    except (ValueError, RuntimeError) as exc: raise HTTPException(409, str(exc)) from exc
    return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)


@router.post("/{session_id}/reference-layout/lock")
def lock(session_id: str, body: LockRequest, key: str | None = Header(None, alias="Idempotency-Key")):
    if not key or len(key) > 200: raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    repo = WorkbenchRepository(); data = repo.get(session_id)
    if not data: raise HTTPException(404, "工作会话不存在")
    current = data["state"].get("reference_layout") or {}
    digest = request_hash(body.dict())
    if _replay(current, "lock", key, digest):
        return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)
    if data["version"] != body.target_version: raise HTTPException(409, "工作会话版本已变化")
    if (current.get("job_status") != "COMPLETED" or current.get("source_sha256") != body.source_sha256
            or current.get("version") != body.version or current.get("layout_hash") != body.layout_hash):
        raise HTTPException(409, "原件或版式版本已变化，请重新读取")
    if not current.get("preview_asset_id") or (current.get("preview_report") or {}).get("page_count") != len((current.get("layout") or {}).get("pages", [])):
        raise HTTPException(422, "模板预览未生成或页面数未通过核对，不能锁定")
    layout = current.get("layout") or current
    structure = data["state"].get("structure")
    if not isinstance(structure, dict): raise HTTPException(422, "结构题号尚未确认")
    assert_lockable(layout, body.question_bindings, body.header_bindings, body.material_group_bindings,
        source_sha256=body.source_sha256, version=body.version)
    bindings_digest = binding_hash(body.question_bindings, body.header_bindings, body.material_group_bindings)
    updated = _remember(dict(current, status="LOCKED", locked=True, locked_version=body.version,
        fidelity_policy=body.fidelity_policy, locked_fidelity_policy=body.fidelity_policy,
        locked_layout_hash=body.layout_hash, locked_source_sha256=body.source_sha256,
        question_bindings=body.question_bindings, header_bindings=body.header_bindings,
        material_group_bindings=body.material_group_bindings,
        structure_version=structure.get("version"), bindings_hash=bindings_digest,
        locked_bindings_hash=bindings_digest), "lock", key, digest)
    task = data["state"].get("task") or {}
    generation = PostgresJobRepository().get_by_job_id(task.get("id")) if task.get("id") else None
    try:
        assert_structure_bindings(updated, structure, generation if generation and generation.get("status") == "COMPLETED" else None,
            PostgresJobRepository().results(task["id"]) if generation and generation.get("status") == "COMPLETED" else ())
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    if not LayoutJobRepository().update_session_layout(session_id, current["template_id"], body.source_sha256,
            updated, expected_version=body.target_version):
        raise HTTPException(409, "工作会话或原件来源已变化")
    return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)


@router.post("/{session_id}/reference-layout/render")
def render(session_id: str, body: RenderRequest,
           key: str | None = Header(None, alias="Idempotency-Key")):
    if not key or len(key) > 200: raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    repo = WorkbenchRepository(); data = repo.get(session_id)
    if not data: raise HTTPException(404, "工作会话不存在")
    record = data["state"].get("reference_layout") or {}
    digest = request_hash(body.dict())
    if _replay(record, "render", key, digest):
        return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)
    if data["version"] != body.target_version: raise HTTPException(409, "工作会话版本已变化")
    if (record.get("status") != "LOCKED" or record.get("source_sha256") != body.source_sha256
            or record.get("locked_source_sha256") != body.source_sha256 or record.get("version") != body.version
            or record.get("locked_version") != body.version or record.get("layout_hash") != body.layout_hash
            or record.get("locked_layout_hash") != body.layout_hash
            or record.get("bindings_hash") != binding_hash(record.get("question_bindings", []), record.get("header_bindings", []), record.get("material_group_bindings", []))
            or record.get("locked_bindings_hash") != record.get("bindings_hash")):
        raise HTTPException(409, "未锁定的版式版本不能生成")
    if record.get("structure_version") != (data["state"].get("structure") or {}).get("version"):
        raise HTTPException(409, "模板结构版本已变化，原版式绑定已失效")
    job = data["state"].get("task") or {}
    generation = PostgresJobRepository().get_by_job_id(job.get("id")) if job.get("id") else None
    if not generation or generation.get("status") != "COMPLETED": raise HTTPException(409, "当前会话没有已完成的题目")
    results = PostgresJobRepository().results(job["id"])
    try:
        from services.workbench.reference_layout_content import generated_content
        from services.workbench.reference_layout_renderer import render_reference_template
        from services.workbench.reference_layout_docx_source import resolve_source_docx_for_render
        content = generated_content(generation, results, record, data["state"].get("structure") or {})
        source_docx = resolve_source_docx_for_render(record)
        docx, pdf, report = render_reference_template(record, content, source_docx=source_docx)
    except Exception as exc:
        report = getattr(exc, "fit_report", None)
        if report:
            if not LayoutJobRepository().update_session_layout(session_id, record["template_id"], body.source_sha256,
                    _remember(dict(record, fit_report=report, render_files=[]), "render", key, digest), expected_version=body.target_version):
                raise HTTPException(409, "工作会话或原件来源已变化")
            return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)
        raise HTTPException(422, "已锁定版式无法排版") from exc
    if not report.get("accepted") or report.get("overflow"):
        if not LayoutJobRepository().update_session_layout(session_id, record["template_id"], body.source_sha256,
                _remember(dict(record, fit_report=report, render_files=[]), "render", key, digest), expected_version=body.target_version):
            raise HTTPException(409, "工作会话或原件来源已变化")
        return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)
    store = TemplateFileStore(); tid = record["template_id"]
    refs = [store.save(tid, "参考版式成卷.docx", docx), store.save(tid, "参考版式成卷.pdf", pdf)]
    LayoutJobRepository().register_assets(session_id, tid, body.version, refs, kind="generated")
    added = _remember(dict(record, fit_report=report, render_files=refs), "render", key, digest)
    if not LayoutJobRepository().update_session_layout(session_id, tid, body.source_sha256,
            added, expected_version=body.target_version):
        raise HTTPException(409, "工作会话或原件来源已变化")
    return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)


@router.post("/{session_id}/reference-layout/adapt-overflow")
def adapt_overflow(session_id: str, body: AdaptRequest,
                   key: str | None = Header(None, alias="Idempotency-Key")):
    if not key or len(key) > 200: raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    data = WorkbenchRepository().get(session_id)
    if not data: raise HTTPException(404, "工作会话不存在")
    try:
        job = LayoutJobRepository().admit_adaptation(session_id, body.target_version,
            body.source_sha256, body.layout_hash, key)
    except RuntimeError as exc: raise HTTPException(409, str(exc)) from exc
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    if not job: raise HTTPException(404, "工作会话不存在")
    return __import__("services.workbench.snapshot", fromlist=["snapshot"]).snapshot(session_id)


