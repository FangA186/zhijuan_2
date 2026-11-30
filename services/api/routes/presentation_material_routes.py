from fastapi import APIRouter, Depends, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool
from services.presentations.materials import save
from services.upload_limits import MAX_FILE_BYTES
from .exam_activity_routes import local_teacher

router = APIRouter(prefix='/v1/presentations', tags=['presentations'], dependencies=[Depends(local_teacher)])


@router.post('/materials', status_code=201)
async def upload(request: Request, filename: str = Query(min_length=1,max_length=255)):
    if request.headers.get('content-type','').split(';')[0] != 'application/octet-stream':
        raise HTTPException(415,'请以文件内容上传附件')
    data = bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>MAX_FILE_BYTES:
            raise HTTPException(413,'单个附件不能超过 50MB')
        data.extend(chunk)
    try:
        return await run_in_threadpool(save,filename,bytes(data))
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503,'本地文档转换服务不可用，请重试或另存为新版 Office 文件') from exc
