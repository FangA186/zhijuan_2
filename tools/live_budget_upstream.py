"""Responses transport to the configured GPT relay; errors retain no prompt text."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

try:
    from tools.live_budget_responses import UPSTREAM, public_response
except ModuleNotFoundError:
    from live_budget_responses import UPSTREAM, public_response

_SAFE_PROVIDER_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_MAX_ERROR_BODY_BYTES = 8192


class ProviderHTTPError(Exception):
    def __init__(self, status: int, metadata: dict):
        self.status = status
        self.metadata = metadata
        super().__init__("provider_http_error")


def safe_provider_token(value):
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if _SAFE_PROVIDER_TOKEN.fullmatch(value) else None


def provider_error_metadata(error) -> dict:
    payload = {}
    try:
        raw = error.read(_MAX_ERROR_BODY_BYTES)
        payload = json.loads(raw) if raw else {}
    except Exception:
        pass
    finally:
        try:
            error.close()
        except Exception:
            pass
    payload = payload if isinstance(payload, dict) else {}
    details = payload.get("error")
    details = details if isinstance(details, dict) else {}
    headers = getattr(error, "headers", None)
    return {
        "provider_error_type": safe_provider_token(details.get("type")) or "http_error",
        "provider_error_code": safe_provider_token(details.get("code")),
        "provider_request_id": safe_provider_token(headers.get("x-request-id") if headers else None)
            or safe_provider_token(details.get("request_id") or payload.get("request_id") or payload.get("id")),
    }


def is_known_provider_rejection(status: int) -> bool:
    return isinstance(status, int) and 400 <= status < 500 and status != 408


def forward_upstream(body: bytes, upstream_key: str) -> tuple[int, bytes]:
    req = urllib.request.Request(UPSTREAM, data=body, method="POST", headers={
        "Authorization": f"Bearer {upstream_key}",
        "Content-Type": "application/json",
        "x-openai-actor-authorization": "local-image-extension",
    })
    try:
        with urllib.request.urlopen(req, timeout=360) as response:
            result = json.loads(response.read())
            if not isinstance(result, dict):
                raise ValueError("invalid Responses payload")
            return response.status, json.dumps(public_response(result), ensure_ascii=False).encode()
    except urllib.error.HTTPError as exc:
        raise ProviderHTTPError(exc.code, provider_error_metadata(exc)) from None
