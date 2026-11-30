"""Exchange WeChat Mini Program js_code via auth.code2Session."""
from __future__ import annotations

import httpx

WECHAT_CODE2SESSION_URL = "https://api.weixin.qq.com/sns/jscode2session"

_ERRCODE_MAP: dict[int, tuple[int, str, str]] = {
    40029: (400, "WECHAT_CODE_INVALID", "微信登录凭证无效或已过期，请重新点击登录。"),
    40163: (400, "WECHAT_CODE_USED", "微信登录凭证已被使用，请重新点击登录。"),
    40013: (503, "WECHAT_APPID_INVALID", "小程序 AppID 或 AppSecret 配置无效，请核对后端 .env 配置。"),
    40125: (503, "WECHAT_SECRET_INVALID", "小程序 AppID 或 AppSecret 配置无效，请核对后端 .env 配置。"),
    45011: (429, "WECHAT_RATE_LIMITED", "微信登录请求过于频繁，请稍后重试。"),
}


class WeChatAuthError(Exception):
    """Domain error with safe user-facing message and HTTP status."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def exchange_code_for_session(
    code: str,
    *,
    appid: str,
    appsecret: str,
    timeout: float = 8.0,
) -> dict[str, str]:
    """Call auth.code2Session and return openid, unionid, and session_key."""
    js_code = (code or "").strip()
    if not js_code or len(js_code) > 128:
        raise WeChatAuthError("WECHAT_CODE_REQUIRED", "缺少有效的微信登录凭证。", 400)
    clean_appid = (appid or "").strip()
    clean_secret = (appsecret or "").strip()
    if not clean_appid or not clean_secret:
        raise WeChatAuthError(
            "WECHAT_NOT_CONFIGURED",
            "后端尚未配置 WECHAT_APPID 或 WECHAT_APPSECRET，请先在 .env 中填写并重启服务。",
            503,
        )

    try:
        resp = httpx.get(
            WECHAT_CODE2SESSION_URL,
            params={
                "appid": clean_appid,
                "secret": clean_secret,
                "js_code": js_code,
                "grant_type": "authorization_code",
            },
            timeout=timeout,
        )
    except httpx.TimeoutException as exc:
        raise WeChatAuthError("WECHAT_UPSTREAM_TIMEOUT", "连接微信登录服务超时，请稍后重试。", 502) from exc
    except httpx.HTTPError as exc:
        raise WeChatAuthError("WECHAT_UPSTREAM_ERROR", "连接微信登录服务失败，请检查本机网络。", 502) from exc

    if resp.status_code >= 500:
        raise WeChatAuthError("WECHAT_UPSTREAM_5XX", "微信登录服务暂时不可用，请稍后重试。", 502)

    try:
        data = resp.json()
    except ValueError as exc:
        raise WeChatAuthError("WECHAT_BAD_RESPONSE", "微信登录服务返回格式异常。", 502) from exc

    if not isinstance(data, dict):
        raise WeChatAuthError("WECHAT_BAD_RESPONSE", "微信登录服务返回格式异常。", 502)

    errcode = int(data.get("errcode") or 0)
    if errcode != 0:
        status, err_key, msg = _ERRCODE_MAP.get(
            errcode,
            (502, "WECHAT_API_ERROR", "微信登录服务返回异常，请稍后重试。"),
        )
        raise WeChatAuthError(err_key, msg, status)

    openid = str(data.get("openid") or "").strip()
    session_key = str(data.get("session_key") or "").strip()
    unionid = str(data.get("unionid") or "").strip()
    if not openid or not session_key:
        raise WeChatAuthError("WECHAT_INCOMPLETE_SESSION", "微信登录服务未返回完整会话信息。", 502)

    return {"openid": openid, "unionid": unionid, "session_key": session_key}
