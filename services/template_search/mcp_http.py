"""Per-job authenticated, stateless Streamable HTTP MCP endpoint."""
from __future__ import annotations

import hmac
import json
import os
from typing import Any
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from .tools import TOOLS, TemplateSearchTools

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def _authenticate(request: Request) -> bool:
    expected = os.environ.get("ZHIJUAN_TEMPLATE_MCP_TOKEN", "")
    actual = request.headers.get("authorization", "")
    return len(expected) >= 32 and hmac.compare_digest(actual, f"Bearer {expected}")


def _dispatch(message: dict[str, Any]) -> dict[str, Any] | None:
    method, params = message.get("method"), message.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "zhijuan-search", "version": "1.0"}}
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        try:
            value = TemplateSearchTools().call(params.get("name", ""), params.get("arguments") or {})
            return {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}]}
        except Exception:
            return {"content": [{"type": "text", "text": "受控检索工具失败；不要重试此调用"}], "isError": True}
    raise ValueError("unsupported MCP method")


@app.post("/mcp")
async def mcp_request(request: Request):
    if not _authenticate(request):
        return Response(status_code=401)
    raw = await request.body()
    if len(raw) > 16_384:
        return Response(status_code=413)
    try:
        message = json.loads(raw)
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise ValueError("invalid JSON-RPC")
        result = _dispatch(message)
        if message.get("id") is None:
            return Response(status_code=202)
        return JSONResponse({"jsonrpc": "2.0", "id": message["id"], "result": result})
    except Exception:
        return JSONResponse({"jsonrpc": "2.0", "id": None,
            "error": {"code": -32000, "message": "受控模板检索工具失败"}}, status_code=400)
