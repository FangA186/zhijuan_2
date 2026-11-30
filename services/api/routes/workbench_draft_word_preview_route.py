"""Read-only Word preview, including deterministic errors with no model I/O."""
import logging
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from services.draft_first.docx_helpers import DOCX_MEDIA
from services.draft_first.repository import DraftRepository
from services.draft_first.draft_word_preview import draft_word_preview, recognize_word_preview_slots
from services.draft_first.word_inplace.preview_v2.markers import PreviewLayoutError
from services.public_errors.normalize import normalize_error
from services.workbench.repository import WorkbenchConflict

_logger = logging.getLogger(__name__)
_no_store = {'Cache-Control': 'private, no-store'}


class RecognizeSlotsBody(BaseModel):
    content_revision: int = Field(ge=1)
    authorize_model: bool = False


class WordPreviewRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            code = None
            try:
                return await handler(request)
            except (HTTPException, StarletteHTTPException) as exc:
                status, message = exc.status_code, str(exc.detail)
            except WorkbenchConflict as exc:
                status, message = 409, str(exc)
            except RequestValidationError:
                status, message = 422, '初稿版本格式有误，请刷新后重试。'
            except PreviewLayoutError as exc:
                status, code, message = 422, 'TEMPLATE_LAYOUT_UNRECOGNIZED', str(exc)
            except ValueError as exc:
                status, message = 422, str(exc)
            except OSError:
                status, message = 503, '无法读取预览所需文件，请重试。'
            except Exception as exc:
                _logger.error('Word preview failed (%s)', type(exc).__name__)
                status, message = 500, 'Word 预览生成失败，请重试。'
            trace_id = request.headers.get('x-trace-id') or str(uuid4())
            error = normalize_error(code=code or f'HTTP_{status}', status=status,
                                    message=message[:500], trace_id=trace_id)
            return JSONResponse(status_code=status, content=error.to_dict(), headers=_no_store)

        return handle


router = APIRouter(route_class=WordPreviewRoute)


@router.get('/sessions/{sid}/draft-word-preview')
def word_preview(sid: str, content_revision: int = Query(ge=1)):
    document = draft_word_preview(DraftRepository(), sid, content_revision)
    return Response(document, media_type=DOCX_MEDIA, headers={
        **_no_store, 'Content-Disposition': 'attachment; filename="draft-preview.docx"',
    })


@router.post('/sessions/{sid}/draft-word-preview/recognize-slots')
def recognize_word_preview_template_slots(sid: str, body: RecognizeSlotsBody):
    if not body.authorize_model:
        raise HTTPException(status_code=400, detail='请确认授权使用 AI 识别模板结构。')
    result = recognize_word_preview_slots(DraftRepository(), sid, body.content_revision)
    return JSONResponse(content=result, headers=_no_store)
