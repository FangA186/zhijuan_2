"""Zero-AI REST endpoints for phase-1 multi-paper batch manifests."""
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from services.exam_batches import (
    BatchManifestRepository,
    SaveBatchManifestRequest,
    current_teacher_owner,
)
from services.workbench.repository import WorkbenchConflict
from .exam_activity_routes import local_teacher
from .workbench_draft_routes import _key

router = APIRouter(prefix='/v1/workbench/sessions', dependencies=[Depends(local_teacher)])


def _run(action):
    try:
        return action()
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        message = str(exc)
        status = 404 if '不存在' in message else 422
        raise HTTPException(status, message) from exc


@router.get('/{sid}/batch-manifest')
def get_batch_manifest(sid: str, owner_id: str = Depends(current_teacher_owner)):
    return _run(lambda: BatchManifestRepository().get_manifest(sid, owner_id))


@router.put('/{sid}/batch-manifest')
def save_batch_manifest(
    sid: str,
    body: SaveBatchManifestRequest,
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    rows = [row.model_dump() for row in body.rows]
    return _run(lambda: BatchManifestRepository().save_manifest(
        sid,
        owner_id,
        body.target_version,
        body.expected_manifest_revision,
        _key(key),
        body.mode,
        body.common_values,
        rows,
    ))


@router.delete('/{sid}/batch-manifest')
def clear_batch_manifest(
    sid: str,
    target_version: int = Query(ge=1),
    expected_manifest_revision: int = Query(ge=0),
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: BatchManifestRepository().clear_manifest(
        sid,
        owner_id,
        target_version,
        expected_manifest_revision,
        _key(key),
    ))
