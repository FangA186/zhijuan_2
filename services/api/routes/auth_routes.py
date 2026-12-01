"""Web teacher registration, password login, session inspection, and logout routes."""
from __future__ import annotations

from typing import Literal
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from services.auth import (
    AuthError,
    SESSION_COOKIE_NAME,
    SESSION_TTL_DAYS,
    default_teacher_auth_store,
    extract_session_token,
    resolve_authenticated_teacher,
)

router = APIRouter(prefix="/v1/auth", tags=["teacher-auth"])
_NO_STORE = {"Cache-Control": "private, no-store"}
_COOKIE_MAX_AGE = SESSION_TTL_DAYS * 86400


class TeacherRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=40)
    identifier: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    account_type: Literal["teacher", "school"] = "teacher"
    school_name: str = Field(default="", max_length=80)
    stage: Literal["primary", "junior", "senior"] = "junior"


class TeacherLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    identifier: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=6, max_length=128)


def _is_https(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto == "https"


def _err(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"code": code, "message": message}, headers=_NO_STORE)


def _set_session_cookie(response: JSONResponse, request: Request, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=_COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=_is_https(request),
        path="/",
    )


@router.post("/register")
def register_teacher(body: TeacherRegisterRequest, request: Request):
    try:
        user, token, expires_at = default_teacher_auth_store().register(
            name=body.name,
            identifier=body.identifier,
            password=body.password,
            account_type=body.account_type,
            school_name=body.school_name,
            stage=body.stage,
        )
    except AuthError as exc:
        return _err(exc.status_code, exc.code, exc.message)

    resp = JSONResponse(
        status_code=200,
        content={"access_token": token, "token_type": "Bearer", "expires_at": expires_at, "user": user},
        headers=_NO_STORE,
    )
    _set_session_cookie(resp, request, token)
    return resp


@router.post("/login")
def login_teacher(body: TeacherLoginRequest, request: Request):
    try:
        user, token, expires_at = default_teacher_auth_store().login_password(
            identifier=body.identifier,
            password=body.password,
        )
    except AuthError as exc:
        return _err(exc.status_code, exc.code, exc.message)

    resp = JSONResponse(
        status_code=200,
        content={"access_token": token, "token_type": "Bearer", "expires_at": expires_at, "user": user},
        headers=_NO_STORE,
    )
    _set_session_cookie(resp, request, token)
    return resp


@router.get("/me")
def get_current_teacher(request: Request):
    user = resolve_authenticated_teacher(request)
    if not user:
        return _err(401, "AUTH_REQUIRED", "请先登录教师账号。")
    return JSONResponse(status_code=200, content={"user": user}, headers=_NO_STORE)


@router.post("/logout")
def logout_teacher(request: Request):
    token = extract_session_token(request)
    if token:
        try:
            default_teacher_auth_store().revoke_session(token)
        except Exception:
            pass
    resp = JSONResponse(status_code=200, content={"ok": True}, headers=_NO_STORE)
    resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="lax")
    return resp
