"""Local-teacher template originals, confirmations and durable search commands."""
import base64
import binascii
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from services.regions import list_regions
from services.template_search.confirmations import TemplateConflict
from services.template_search.contracts import TemplateConfirmRequest, TemplateSearchRequest, TemplateUploadRequest
from services.template_search.job_repository import SearchLeaseBusy
from services.template_search.job_service import SearchNotReady, SearchRequestConflict, TemplateSearchJobService
from services.template_search.service import TemplateService
from services.template_search.preview import render_pdf_page
from services.template_search.storage import MAX_FILE_BYTES, MAX_TOTAL_BYTES
from services.template_search.policy import SearchDisabled, UploadedReferenceRequired
from services.template_documents.repository import DraftConflict
from .exam_activity_routes import local_teacher

router = APIRouter(prefix='/v1/exams', dependencies=[Depends(local_teacher)])


def _invoke(action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except SearchDisabled as exc:
        raise HTTPException(410, {'code': exc.code, 'message': str(exc)}) from exc
    except UploadedReferenceRequired as exc:
        raise HTTPException(422, {'code': exc.code, 'message': str(exc)}) from exc
    except (TemplateConflict, DraftConflict, SearchRequestConflict, SearchLeaseBusy) as exc:
        raise HTTPException(409, str(exc)) from exc
    except SearchNotReady as exc:
        raise HTTPException(503, {'code': 'SEARCH_NOT_READY', 'message': str(exc)}) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, '模板原件不存在') from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        # Do not expose database connection strings or original document contents.
        raise HTTPException(503, '模板服务暂不可用，请保留当前选择并稍后读取状态') from exc


def _required(value, message: str):
    if value is None:
        raise HTTPException(404, message)
    return value


def _decode_files(payload: TemplateUploadRequest) -> list[tuple[str, bytes]]:
    if sum(len(item.content_base64) for item in payload.files) > MAX_TOTAL_BYTES * 4 // 3 + 65536:
        raise HTTPException(413, '单次上传总大小不得超过50 MB')
    result, total = [], 0
    for item in payload.files:
        encoded = item.content_base64.strip()
        if encoded.startswith('data:'):
            prefix, separator, encoded = encoded.partition(',')
            if not separator or not prefix.endswith(';base64'):
                raise HTTPException(422, '文件数据必须使用Base64格式')
        if len(encoded) > (MAX_FILE_BYTES + 2) // 3 * 4:
            raise HTTPException(413, '单个文件不得超过50 MB')
        try:
            content = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(422, '文件Base64数据不合法') from exc
        total += len(content)
        if len(content) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
            raise HTTPException(413, '上传文件超过大小限制')
        if not content:
            raise HTTPException(422, '上传文件不能为空')
        result.append((item.filename, content))
    return result


@router.get('/regions')
def regions():
    return list_regions()


@router.post('/templates/upload', status_code=202)
def upload_template(payload: TemplateUploadRequest, idempotency_key: str | None = Header(None, alias='Idempotency-Key')):
    from services.template_documents.service import TemplateDocumentService
    if not idempotency_key:
        raise HTTPException(412, 'Idempotency-Key header is required')
    context = payload.model_dump(exclude={'files'})
    files = _decode_files(payload)
    return _invoke(lambda: TemplateDocumentService().upload(files, idempotency_key=idempotency_key, **context))


@router.get('/templates/current-selection')
def current_selection():
    return _invoke(TemplateService.get_current_selection)


@router.get('/templates/{template_id}')
def get_template(template_id: str, version: int | None = Query(None, ge=1)):
    return _required(_invoke(TemplateService.get_template, template_id, version), '模板不存在')


@router.get('/templates/{template_id}/assets/{asset_id}', response_class=Response, responses={
    200: {'content': {'application/octet-stream': {'schema': {'type': 'string', 'format': 'binary'}}}},
})
def original_asset(template_id: str, asset_id: str, download: bool = False):
    ref, content = _required(_invoke(TemplateService.read_asset, template_id, asset_id), '模板原件不存在')
    inline = ref['media_type'] == 'application/pdf' or ref['media_type'].startswith('image/')
    disposition = 'attachment' if download or not inline else 'inline'
    filename = quote(ref['filename'], safe='')
    return Response(content, media_type=ref['media_type'], headers={
        'Content-Disposition': f"{disposition}; filename*=UTF-8''{filename}",
        'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff',
    })


@router.get('/templates/{template_id}/assets/{asset_id}/pages/{page}', response_class=Response,
            responses={200: {'content': {'image/png': {'schema': {'type': 'string', 'format': 'binary'}}}}})
def original_pdf_page(template_id: str, asset_id: str, page: int):
    ref, content = _required(_invoke(TemplateService.read_asset, template_id, asset_id), '模板原件不存在')
    if ref['media_type'] != 'application/pdf':
        raise HTTPException(422, '只有PDF使用分页预览；图片可直接查看原件')
    image = _invoke(render_pdf_page, content, page)
    return Response(image, media_type='image/png', headers={
        'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff',
    })


@router.post('/templates/{template_id}/confirm')
def confirm_template(template_id: str, payload: dict, if_match: str | None = Header(None, alias='If-Match')):
    if 'draft_version' in payload:
        from services.api.routes.template_document_routes import ConfirmV2Request
        from services.template_documents.service import TemplateDocumentService
        import re
        try:
            payload = ConfirmV2Request.model_validate(payload).model_dump()
        except Exception as exc:
            raise HTTPException(422, 'v2 confirmation body is invalid') from exc
        match = re.fullmatch(r'\"([0-9]+)\"', if_match or '')
        if not match or int(match.group(1)) != payload['draft_version']:
            raise HTTPException(412, 'If-Match must match draft_version')
        return _invoke(lambda: TemplateDocumentService().confirm(template_id, int(match.group(1)), payload))
    current = _invoke(TemplateService.get_template, template_id)
    from services.template_documents.repository import TemplateDocumentRepository
    draft = _invoke(lambda: TemplateDocumentRepository().get_draft(template_id))
    if draft is not None or (current and current.get('document_v2') is not None):
        raise HTTPException(409, 'v2 templates must be confirmed against the current document draft')
    return _invoke(lambda: TemplateService.confirm(template_id, TemplateConfirmRequest.model_validate(payload).model_dump()))


@router.post('/template-search/jobs', status_code=202)
def start_search(payload: TemplateSearchRequest, idempotency_key: str | None = Header(None)):
    raise HTTPException(410, {'code': 'REFERENCE_SEARCH_DISABLED',
                            'message': '参考卷查找暂时关闭，请上传参考卷。'})


@router.get('/template-search/jobs/{job_id}')
def get_search(job_id: str):
    return _required(_invoke(lambda: TemplateSearchJobService().get(job_id)), '检索任务不存在')


@router.post('/template-search/jobs/{job_id}/cancel')
def cancel_search(job_id: str):
    return _required(_invoke(lambda: TemplateSearchJobService().cancel(job_id)), '检索任务不存在')
