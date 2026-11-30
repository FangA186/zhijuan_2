"""Use the same error object for SSE failures, with per-stream event deduplication."""
import json
from uuid import NAMESPACE_URL, uuid5
from starlette.concurrency import run_in_threadpool
from .normalize import normalize_error
from .explainer import explain


async def error_event(code, identity, message, status=503):
    error = normalize_error(code=code, status=status, message=message, trace_id=identity)
    error.id = str(uuid5(NAMESPACE_URL, 'stream:' + code + ':' + identity))
    result = await run_in_threadpool(explain, error)
    return 'event: error\ndata: ' + json.dumps(result.to_dict(), ensure_ascii=False) + '\n\n'
