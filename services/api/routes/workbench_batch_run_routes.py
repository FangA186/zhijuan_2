"""Phase-2 REST routes for batch run admission, progress, cancel, retry and grouped history."""
from fastapi import APIRouter, Depends, Header, HTTPException
from services.exam_batches.auth import current_teacher_owner
from services.exam_batches.history import list_grouped_history
from services.exam_batches.run_models import CancelBatchRunRequest, RetryBatchItemRequest, StartBatchRunRequest
from services.exam_batches.run_repository import BatchRunRepository
from services.workbench.repository import WorkbenchConflict
from .exam_activity_routes import local_teacher
from .workbench_draft_routes import _key

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


def _run(action):
    try:
        return action()
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        msg = str(exc)
        raise HTTPException(404 if '不存在' in msg else 422, msg) from exc


@router.get('/batch-history')
def get_grouped_sessions(owner_id: str = Depends(current_teacher_owner)):
    return _run(lambda: list_grouped_history(owner_id))


@router.get('/sessions/{sid}/batch-runs')
def list_session_batch_runs(sid: str, owner_id: str = Depends(current_teacher_owner)):
    return {'items': _run(lambda: BatchRunRepository().list_runs_for_session(sid, owner_id))}


@router.post('/sessions/{sid}/batch-runs', status_code=202)
def start_batch_run(
    sid: str,
    body: StartBatchRunRequest,
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: BatchRunRepository().start_batch_run(
        sid,
        owner_id,
        body.target_version,
        body.expected_manifest_revision,
        _key(key),
        body.budget_tokens_limit,
        body.authorize_model,
        confirmation_nonce=body.confirmation_nonce,
        reopen=body.reopen,
    ))


@router.get('/batch-runs/{run_id}')
def get_batch_run(run_id: str, owner_id: str = Depends(current_teacher_owner)):
    return _run(lambda: BatchRunRepository().get_run(run_id, owner_id))


@router.post('/batch-runs/{run_id}/cancel')
def cancel_batch_run(
    run_id: str,
    body: CancelBatchRunRequest | None = None,
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: BatchRunRepository().cancel_remaining(run_id, owner_id, _key(key)))


@router.post('/batch-runs/{run_id}/items/{item_id}/retry', status_code=202)
def retry_batch_item(
    run_id: str,
    item_id: str,
    body: RetryBatchItemRequest,
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: BatchRunRepository().retry_item(
        run_id,
        item_id,
        owner_id,
        _key(key),
        body.authorize_model,
        extra_budget_tokens=body.extra_budget_tokens,
    ))
