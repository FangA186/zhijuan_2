"""Local teacher interruption, immutable input revision and explicit reparse."""
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from services.workbench.control_repository import ControlRepository
from services.workbench.input_revision import apply_revision
from services.workbench.repository import WorkbenchConflict
from services.workbench.snapshot import snapshot
from .exam_activity_routes import local_teacher

router = APIRouter(prefix='/v1/workbench', dependencies=[Depends(local_teacher)])


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class FileRevision(Strict):
    id: str = Field(min_length=1, max_length=200)
    purpose: Literal['template', 'supplementary']
    material_text: str = Field(default='', max_length=8000)


class InputRevision(Strict):
    message_id: str = Field(min_length=1, max_length=250)
    text: str = Field(max_length=8000)
    files: list[FileRevision] = Field(max_length=10)


class ApplyRevision(Strict):
    revision_id: str = Field(min_length=1, max_length=150)
    authorize_model: Literal[True]


def run(action):
    try: return action()
    except FileNotFoundError as exc: raise HTTPException(404, str(exc)) from exc
    except (WorkbenchConflict, RuntimeError) as exc: raise HTTPException(409, str(exc)) from exc
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc


def version(value):
    if not value or not value.isdigit() or int(value) < 1: raise HTTPException(422, '需要有效If-Match会话版本')
    return int(value)


@router.post('/sessions/{session_id}/interrupt')
def interrupt(session_id: str, if_match: str = Header(...), idempotency_key: str = Header(...)):
    run(lambda: ControlRepository().mutate(session_id, version(if_match), idempotency_key, 'interrupt', {}))
    return snapshot(session_id)


@router.post('/sessions/{session_id}/interrupt/return-to-materials')
def return_to_materials(session_id: str, if_match: str = Header(...), idempotency_key: str = Header(...)):
    run(lambda: ControlRepository().mutate(session_id, version(if_match), idempotency_key, 'return-to-materials', {}))
    return snapshot(session_id)


@router.post('/sessions/{session_id}/layout-fallback')
def layout_fallback(session_id: str, if_match: str = Header(...), idempotency_key: str = Header(...)):
    from services.workbench.layout_fallback import authorize
    run(lambda: authorize(session_id, version(if_match), idempotency_key))
    return snapshot(session_id)


@router.post('/sessions/{session_id}/input-revisions')
def revise(session_id: str, body: InputRevision, if_match: str = Header(...), idempotency_key: str = Header(...)):
    run(lambda: ControlRepository().mutate(session_id, version(if_match), idempotency_key, 'revise', body.model_dump()))
    return snapshot(session_id)


@router.post('/sessions/{session_id}/interrupt/reconcile')
def reconcile(session_id: str):
    from services.workbench.control_reconcile import reconcile_interrupt
    run(lambda: reconcile_interrupt(session_id))
    return snapshot(session_id)


@router.post('/sessions/{session_id}/reconciling/archive')
def archive_reconciling(session_id: str, if_match: str = Header(...), idempotency_key: str = Header(...)):
    run(lambda: ControlRepository().mutate(session_id, version(if_match), idempotency_key, 'archive-reconciling', {}))
    return snapshot(session_id)


@router.post('/sessions/{session_id}/input-revisions/apply')
def apply(session_id: str, body: ApplyRevision, if_match: str = Header(...), idempotency_key: str = Header(...)):
    from services.workbench.execution_runtime import require_background
    require_background(session_id, idempotency_key)
    run(lambda: apply_revision(session_id, version(if_match), body.revision_id, idempotency_key))
    return snapshot(session_id)


@router.get('/sessions/{session_id}/materials/{file_id}')
def material(session_id: str, file_id: str):
    def read():
        from services.workbench.file_reference_admission import resolve_existing_references
        from services.workbench.file_reference_content import reference_context
        repo = ControlRepository().repo
        with repo.psycopg.connect(repo.dsn) as conn:
            refs = resolve_existing_references(conn, session_id, [file_id])
        data = reference_context({'session_id': session_id, 'file_references': refs})[0]
        return {'text': '\n'.join(x['text'] for x in data['segments']), 'truncated': data['truncated']}
    return run(read)
