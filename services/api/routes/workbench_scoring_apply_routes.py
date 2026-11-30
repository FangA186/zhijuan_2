"""Apply score revisions locally, including deterministic error responses."""
import logging
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Header, Path
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from starlette.exceptions import HTTPException

from services.draft_first.repository import DraftRepository
from services.public_errors.normalize import normalize_error
from services.workbench.repository import WorkbenchConflict

_logger = logging.getLogger(__name__)
ItemID = Annotated[str, StringConstraints(pattern=r'^[A-Za-z0-9][A-Za-z0-9._:-]{0,119}$')]
Points = Annotated[int, Field(strict=True, ge=0)]
ScoreOverrides = Annotated[dict[ItemID, Points], Field(max_length=2000)]
ApplyKey = Annotated[str, Header(alias='Idempotency-Key', min_length=1, max_length=200)]


class ScoringApplyRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            headers = None
            try:
                return await handler(request)
            except HTTPException as exc:
                status, message, headers = exc.status_code, str(exc.detail), exc.headers
            except WorkbenchConflict as exc:
                status, message = 409, str(exc)
            except RequestValidationError:
                status, message = 422, '评分请求格式有误，请检查分值和版本。'
            except ValueError as exc:
                status, message = 422, str(exc)
            except Exception as exc:
                _logger.error('Scoring apply failed (%s)', type(exc).__name__)
                status, message = 500, '评分保存失败，请重试。'
            trace_id = request.headers.get('x-trace-id') or str(uuid4())
            error = normalize_error(code=f'HTTP_{status}', status=status, message=message[:500], trace_id=trace_id)
            return JSONResponse(status_code=status, content=error.to_dict(), headers=headers)

        return handle


router = APIRouter(route_class=ScoringApplyRoute)


class ScoringApplyRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    target_version: int = Field(ge=1)
    score_overrides: ScoreOverrides | None = None


class ReviseScoringRequest(ScoringApplyRequest):
    base_content_revision: int = Field(strict=True, ge=1)
    score_overrides: ScoreOverrides


@router.post('/sessions/{sid}/scoring-proposals/{operation_id}/apply')
def apply_scoring(sid: str, operation_id: str, body: ScoringApplyRequest, key: ApplyKey):
    repo = DraftRepository()
    result = repo.apply_scoring(sid, body.target_version, operation_id, key, body.score_overrides)
    return {'result': result, **repo.paper(sid)}


@router.post('/sessions/{sid}/scoring-revisions/{scoring_revision}/apply')
def revise_scoring(sid: str, scoring_revision: Annotated[int, Path(ge=0)],
                   body: ReviseScoringRequest, key: ApplyKey):
    repo = DraftRepository()
    result = repo.revise_scoring(sid, body.target_version, body.base_content_revision,
                                 scoring_revision, key, body.score_overrides)
    return {'result': result, **repo.paper(sid)}
