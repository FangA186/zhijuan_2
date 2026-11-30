from __future__ import annotations
from fastapi import HTTPException, Request
from ..store import store


def current_exam_only(request: Request, exam_id: str = "current"):
    if exam_id != "current":
        if request.method == 'POST' and request.url.path == f'/v1/exams/{exam_id}/generation-jobs/current/resume':
            from .exam_activity_routes import local_teacher
            from services.workbench.repository import WorkbenchRepository
            from services.exam.job_service import GenerationJobService
            local_teacher(request)
            session = WorkbenchRepository().get(exam_id)
            job = GenerationJobService.repository().get(exam_id)
            workflow = (session or {}).get('state', {}).get('workflow') or {}
            if (session and session.get('exam_id') == exam_id and job
                    and job.get('exam_id') == exam_id and workflow.get('generation_job_id') == job.get('job_id')):
                return
        raise HTTPException(status_code=404, detail="Only the current local draft is configured")


def require_revision(if_match: str | None) -> int:
    if not if_match:
        raise HTTPException(status_code=428, detail="If-Match is required; reload the specification")
    revision = store.get_spec_revision()
    if if_match != f'"{revision}"':
        raise HTTPException(status_code=412, detail="Specification changed; reload before editing")
    return revision
