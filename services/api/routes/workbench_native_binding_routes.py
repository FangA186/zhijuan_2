"""Local teacher admission and explicit GET-only bootstrap reconciliation."""
import re
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StrictBool
from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.native_binding_service import request_native_binding
from services.workbench.snapshot import snapshot

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class NativeBindingRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    authorize_model: StrictBool
    revalidate_job_id: str | None = None


@router.post('/sessions/{session_id}/native-binding')
def native_binding(session_id: str, body: NativeBindingRequest,
                   if_match: str | None = Header(default=None),
                   idempotency_key: str | None = Header(default=None)):
    if if_match is None or idempotency_key is None:
        raise HTTPException(428, '需要If-Match和Idempotency-Key')
    if (not re.fullmatch(r'(?:[0-9]+|"[0-9]+")', if_match)
            or not re.fullmatch(r'[A-Za-z0-9._:-]{1,100}', idempotency_key)):
        raise HTTPException(422, '版本或幂等键格式不正确')
    try:
        request_native_binding(session_id, int(if_match.strip('"')), idempotency_key, body.authorize_model,
                               revalidate_job_id=body.revalidate_job_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, '提交结果待核对；请读取原任务，不要再次提交') from exc
    return snapshot(session_id)


@router.get('/sessions/{session_id}/native-binding/{job_id}')
def get_native_binding(session_id: str, job_id: str, reconcile: bool = Query(default=False)):
    from services.template_documents.jobs import ParseJobRepository
    jobs = ParseJobRepository()
    job = jobs.get(job_id)
    if not job or not job.get('native_bootstrap') or job.get('workbench_session_id') != session_id:
        raise HTTPException(404, '初次绑定任务不存在')
    if reconcile:
        from services.workbench.native_binding_worker import run_native_binding
        run_native_binding(job_id, repository=jobs.jobs, reconcile=True)
    return snapshot(session_id)
