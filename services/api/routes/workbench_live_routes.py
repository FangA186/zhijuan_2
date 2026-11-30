"""In-page live Word preview; a partial DOCX, never a delivered paper."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.live_document import build_live_document
from services.workbench.repository import WorkbenchRepository

router = APIRouter(prefix="/v1/workbench", dependencies=[Depends(local_teacher)])
DOCX_MEDIA = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _live_docx(payload, etag, request):
    headers = {"Cache-Control": "no-store", "Content-Disposition": "inline; filename=live-preview.docx",
               "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=payload, media_type=DOCX_MEDIA, headers=headers)


def _empty(request, tag):
    return _live_docx(build_live_document({}, []), f'"{tag}"', request)


def _source_docx(data):
    template_id = next((item.get("template_id") for item in data.get("files") or []
                        if item.get("kind") == "original" and item.get("template_id")), None)
    if not template_id:
        return None
    from services.template_documents.repository import TemplateDocumentRepository
    from services.template_search.storage import TemplateFileStore
    bundle = TemplateDocumentRepository().get_source_bundle(template_id)
    asset = next((item for item in (bundle or {}).get("assets") or [] if item.get("role") == "original"), None)
    return TemplateFileStore().read(asset["storage_key"]) if asset else None


@router.get("/sessions/{session_id}/live-document")
def live_document(session_id: str, request: Request):
    data = WorkbenchRepository().get(session_id)
    if not data:
        raise HTTPException(404, "工作会话不存在")
    state = data.get("state") or {}
    workflow = state.get("workflow") or {}
    job_id = workflow.get("generation_job_id") or (state.get("task") or {}).get("id")
    if not job_id:
        return _empty(request, "empty")
    from services.api.repositories import PostgresJobRepository
    jobs = PostgresJobRepository()
    job = jobs.get_by_job_id(job_id)
    if not job:
        return _empty(request, "missing")
    rows = jobs.results(job_id)
    source = _source_docx(data)
    return _live_docx(build_live_document(job, rows, source), f'"{job_id}:{len(rows)}:{job.get("version")}"', request)
