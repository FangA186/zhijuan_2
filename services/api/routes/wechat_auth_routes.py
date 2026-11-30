"""WeChat Mini Program login, profile, and session routes."""
from __future__ import annotations

import os
from typing import Literal
from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from services.wechat_auth import WeChatAuthError, default_auth_store, exchange_code_for_session

router = APIRouter(prefix="/v1/auth/wechat", tags=["wechat-auth"])
_NO_STORE = {"Cache-Control": "private, no-store"}


class WechatLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    code: str = Field(min_length=1, max_length=128)
    nickname: str | None = Field(default=None, max_length=40)
    avatar_url: str | None = Field(default=None, max_length=500)


class WechatProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str | None = Field(default=None, min_length=1, max_length=40)
    school_name: str | None = Field(default=None, max_length=80)
    stage: Literal["primary", "junior", "senior"] | None = None
    avatar_url: str | None = Field(default=None, max_length=500)


def _err_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"code": code, "message": message}, headers=_NO_STORE)


def _ok_response(payload: dict) -> JSONResponse:
    return JSONResponse(status_code=200, content=payload, headers=_NO_STORE)


def _credentials() -> tuple[str, str]:
    appid = (
        os.environ.get("WECHAT_APPID")
        or os.environ.get("WECHAT_APP_ID")
        or os.environ.get("APPID")
        or os.environ.get("appid")
        or ""
    ).strip()
    secret = os.environ.get("WECHAT_APPSECRET", "").strip()
    return appid, secret


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1].strip()
    return token or None


@router.post("/login")
def wechat_login(body: WechatLoginRequest):
    appid, appsecret = _credentials()
    try:
        wx_session = exchange_code_for_session(body.code, appid=appid, appsecret=appsecret)
    except WeChatAuthError as exc:
        return _err_response(exc.status_code, exc.code, exc.message)

    store = default_auth_store()
    user, access_token, expires_at, is_new = store.upsert_user_and_create_session(
        openid=wx_session["openid"],
        unionid=wx_session["unionid"],
        session_key=wx_session["session_key"],
        nickname=body.nickname,
        avatar_url=body.avatar_url,
    )
    return _ok_response({
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_at": expires_at,
        "is_new_user": is_new,
        "user": user,
    })


@router.get("/me")
def wechat_me(authorization: str | None = Header(default=None)):
    token = _bearer_token(authorization)
    if not token:
        return _err_response(401, "AUTH_REQUIRED", "登录态缺失，请重新登录。")
    user = default_auth_store().get_user_by_token(token)
    if not user:
        return _err_response(401, "AUTH_EXPIRED", "登录已过期或已退出，请重新登录。")
    return _ok_response({"user": user})


@router.patch("/me")
def update_wechat_me(body: WechatProfilePatch, authorization: str | None = Header(default=None)):
    token = _bearer_token(authorization)
    if not token:
        return _err_response(401, "AUTH_REQUIRED", "登录态缺失，请重新登录。")
    store = default_auth_store()
    user = store.get_user_by_token(token)
    if not user:
        return _err_response(401, "AUTH_EXPIRED", "登录已过期或已退出，请重新登录。")
    updated = store.update_user_profile(
        user["user_id"],
        name=body.name,
        school_name=body.school_name,
        stage=body.stage,
        avatar_url=body.avatar_url,
    )
    if not updated:
        return _err_response(404, "USER_NOT_FOUND", "用户记录不存在。")
    return _ok_response({"user": updated})


@router.post("/logout")
def wechat_logout(authorization: str | None = Header(default=None)):
    token = _bearer_token(authorization)
    if not token:
        return _err_response(401, "AUTH_REQUIRED", "登录态缺失，请重新登录。")
    default_auth_store().revoke_session(token)
    return _ok_response({"ok": True})
