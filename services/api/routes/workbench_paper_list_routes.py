"""Zero-AI REST endpoints for Step-1 multi-paper list groups."""
from fastapi import APIRouter, Depends, Header, HTTPException
from services.exam_batches.auth import current_teacher_owner
from services.exam_batches.paper_list_models import (
    BulkPaperListGroupsRequest,
    PaperListDraftRequest,
    PaperListGroupInput,
)
from services.exam_batches.paper_list_repository import PaperListRepository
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
        msg = str(exc)
        raise HTTPException(404 if '不存在' in msg else 422, msg) from exc


@router.get('/{sid}/paper-list')
def get_paper_list(sid: str, owner_id: str = Depends(current_teacher_owner)):
    return _run(lambda: PaperListRepository().get_paper_list(sid, owner_id))


@router.post('/{sid}/paper-list/groups')
def add_paper_list_group(
    sid: str,
    body: PaperListGroupInput,
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: PaperListRepository().add_group(sid, owner_id, body.model_dump(), _key(key)))


@router.post('/{sid}/paper-list/groups/bulk')
def bulk_add_paper_list_groups(
    sid: str,
    body: BulkPaperListGroupsRequest,
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: PaperListRepository().bulk_add_groups(
        sid, owner_id, [g.model_dump() for g in body.groups], _key(key),
    ))


@router.put('/{sid}/paper-list/groups/{group_id}')
def update_paper_list_group(
    sid: str,
    group_id: str,
    body: PaperListGroupInput,
    key: str | None = Header(None, alias='Idempotency-Key'),
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: PaperListRepository().update_group(
        sid, owner_id, group_id, body.model_dump(), _key(key),
    ))


@router.delete('/{sid}/paper-list/groups/{group_id}')
def delete_paper_list_group(sid: str, group_id: str, owner_id: str = Depends(current_teacher_owner)):
    return _run(lambda: PaperListRepository().delete_group(sid, owner_id, group_id))


@router.put('/{sid}/paper-list/draft')
def save_paper_list_draft(
    sid: str,
    body: PaperListDraftRequest,
    owner_id: str = Depends(current_teacher_owner),
):
    return _run(lambda: PaperListRepository().save_draft(sid, owner_id, body.draft))
