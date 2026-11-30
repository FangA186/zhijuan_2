"""Phase-3 REST routes for parallel-paper comparison and role-separated ZIP delivery."""
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from services.exam_batches.auth import current_teacher_owner
from services.exam_batches.comparison import BatchComparisonRepository
from services.exam_batches.zip_export import BatchDeliveryRepository
from services.workbench.repository import WorkbenchConflict
from .exam_activity_routes import local_teacher

router = APIRouter(prefix='/v1/workbench/batch-runs', dependencies=[Depends(local_teacher)])


class RunComparisonRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    stage: str = Field(default='draft', pattern='^(draft|scoring)$')
    group_id: str | None = Field(default=None, max_length=64)


class ZipSelectionItem(BaseModel):
    model_config = ConfigDict(extra='forbid')
    item_id: str = Field(min_length=1, max_length=64)
    artifact_id: str = Field(min_length=1, max_length=64)
    confirmation_id: str | None = Field(default=None, max_length=64)


class ExportZipRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    items: list[ZipSelectionItem] = Field(min_length=1, max_length=100)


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


@router.get('/{run_id}/comparisons')
def list_comparisons(run_id: str, owner_id: str = Depends(current_teacher_owner)):
    return {'items': _run(lambda: BatchComparisonRepository().list_comparisons(run_id, owner_id))}


@router.post('/{run_id}/comparisons')
def run_comparison(run_id: str, body: RunComparisonRequest, owner_id: str = Depends(current_teacher_owner)):
    return _run(lambda: BatchComparisonRepository().run_comparison(run_id, owner_id, body.stage, group_id=body.group_id))


@router.get('/{run_id}/delivery')
def get_delivery(run_id: str, owner_id: str = Depends(current_teacher_owner)):
    return _run(lambda: BatchDeliveryRepository().get_delivery_overview(run_id, owner_id))


@router.post('/{run_id}/exports/student-zip')
def export_student_zip(run_id: str, body: ExportZipRequest, owner_id: str = Depends(current_teacher_owner)):
    data, meta = _run(lambda: BatchDeliveryRepository().build_role_zip(
        run_id, owner_id, 'student', [i.model_dump() for i in body.items],
    ))
    filename = quote(f'student_papers_{run_id}.zip')
    return Response(data, media_type='application/zip', headers={
        'Content-Disposition': f"attachment; filename*=UTF-8''{filename}",
        'X-Bundle-Id': meta['bundle_id'],
        'X-Bundle-Sha256': meta['sha256'],
    })


@router.post('/{run_id}/exports/teacher-zip')
def export_teacher_zip(run_id: str, body: ExportZipRequest, owner_id: str = Depends(current_teacher_owner)):
    data, meta = _run(lambda: BatchDeliveryRepository().build_role_zip(
        run_id, owner_id, 'teacher', [i.model_dump() for i in body.items],
    ))
    filename = quote(f'teacher_materials_{run_id}.zip')
    return Response(data, media_type='application/zip', headers={
        'Content-Disposition': f"attachment; filename*=UTF-8''{filename}",
        'X-Bundle-Id': meta['bundle_id'],
        'X-Bundle-Sha256': meta['sha256'],
    })
