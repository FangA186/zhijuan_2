"""Request token extraction and unified teacher session resolution."""
from __future__ import annotations

from typing import Any
from fastapi import Request

from .security import SESSION_COOKIE_NAME
from .store import default_teacher_auth_store


def extract_session_token(request: Request) -> str | None:
    auth = request.headers.get("authorization") or ""
    parts = auth.strip().split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    cookie_token = (request.cookies.get(SESSION_COOKIE_NAME) or "").strip()
    return cookie_token or None


def resolve_authenticated_teacher(request: Request) -> dict[str, Any] | None:
    """Resolve authenticated teacher from web or WeChat Mini Program session token."""
    token = extract_session_token(request)
    if not token:
        return None
    try:
        user = default_teacher_auth_store().get_user_by_token(token)
        if user:
            return user
    except Exception:
        pass
    try:
        from services.wechat_auth import default_auth_store
        wx_user = default_auth_store().get_user_by_token(token)
        if wx_user:
            return wx_user
    except Exception:
        pass
    return None
