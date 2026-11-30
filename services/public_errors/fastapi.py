"""FastAPI exception handlers for the stable public error envelope."""
from uuid import uuid4

from fastapi import FastAPI, Request
from starlette.exceptions import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .explainer import explain
from .normalize import normalize_error


async def _public_error(request, error):
    # Presentation and batch APIs authorize zero model inference on errors.
    path = request.url.path
    if (path.split('/')[:3] == ['', 'v1', 'presentations']
            or path.endswith('/batch-manifest')
            or '/batch-runs' in path
            or '/paper-list' in path
            or path.endswith('/batch-history')):
        return error
    return await run_in_threadpool(explain, error)


def install_public_error_handlers(app: FastAPI) -> None:
    """Install HTTP and validation handlers; preserve status and safe headers."""
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        trace_id = request.headers.get("x-trace-id") or str(uuid4())
        detail = exc.detail if isinstance(exc.detail, str) else "操作未能完成，请检查输入后重试。"
        error = normalize_error(code=f"HTTP_{exc.status_code}", status=exc.status_code,
                                message=detail[:500], trace_id=trace_id)
        error = await _public_error(request, error)
        return JSONResponse(status_code=exc.status_code, content=error.to_dict(),
                            headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        trace_id = request.headers.get("x-trace-id") or str(uuid4())
        # Do not return pydantic input values or exception text; only location/type.
        fields = [{"field": ".".join(str(part) for part in item.get("loc", ())[1:])[:120],
                   "code": str(item.get("type", "invalid"))[:80],
                   "message": "请检查此项的填写格式。"} for item in exc.errors()[:50]]
        error = normalize_error(code="VALIDATION_ERROR", status=422,
                                message="部分填写内容需要调整。", trace_id=trace_id, fields=fields)
        error = await _public_error(request, error)
        return JSONResponse(status_code=422, content=error.to_dict())

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        trace_id = request.headers.get("x-trace-id") or str(uuid4())
        error = normalize_error(code="INTERNAL_ERROR", status=500,
                                message="系统暂时无法完成操作，请稍后重试。", trace_id=trace_id)
        error = await _public_error(request, error)
        return JSONResponse(status_code=500, content=error.to_dict())
