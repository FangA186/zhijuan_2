"""Local teacher preview without saving a template or starting an AI job."""
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from services.template_search.contracts import StrictModel, TemplateFile
from services.template_search.storage import validate_files
from services.template_documents.source_conversion import docx_to_pdf
from .exam_activity_routes import local_teacher
from .template_search_routes import _decode_files, _invoke

router = APIRouter(prefix='/v1/exams/templates', dependencies=[Depends(local_teacher)])


class FilePreviewRequest(StrictModel):
    files: list[TemplateFile] = Field(min_length=1, max_length=1)


@router.post('/preview-file', response_class=Response)
def preview_file(payload: FilePreviewRequest):
    item = _invoke(validate_files, _decode_files(payload))[0]
    if item['media_type'] != 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        raise HTTPException(422, '此接口仅转换 DOCX；PDF 和图片可在浏览器直接预览')
    pdf = _invoke(docx_to_pdf, item['bytes'])
    return Response(pdf, media_type='application/pdf', headers={
        'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff',
        'Content-Disposition': 'inline',
    })
