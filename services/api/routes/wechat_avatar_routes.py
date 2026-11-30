"""WeChat Mini Program avatar upload and retrieval routes (stdlib multipart)."""
from __future__ import annotations

import os
import re
import time
from email.parser import BytesParser
from email.policy import default as email_default
from pathlib import Path

from fastapi import APIRouter, Header, Request, Response
from fastapi.responses import JSONResponse

from services.wechat_auth import default_auth_store

router = APIRouter(prefix="/v1/auth/wechat", tags=["wechat-auth"])
_NO_STORE = {"Cache-Control": "private, no-store"}
_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_AVATAR_DIR = _REPO_ROOT / ".runtime" / "wechat_avatars"
_USER_ID_RE = re.compile(r"^wxu_[0-9a-f]{16}$")
_MAX_BYTES = 2 * 1024 * 1024
_MAX_BODY_BYTES = _MAX_BYTES + 64 * 1024
_EXT_MEDIA = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def _json_resp(status_code: int, payload: dict, *, no_store: bool = True) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=payload, headers=_NO_STORE if no_store else None)


def _avatar_dir() -> Path:
    override = os.environ.get("ZHIJUAN_WECHAT_AVATAR_DIR", "").strip()
    target = Path(override) if override else _DEFAULT_AVATAR_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


def _detect_ext(raw: bytes) -> str | None:
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


def _extract_image_bytes(content_type: str, body: bytes) -> bytes:
    if "multipart/form-data" in content_type.lower():
        header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1", errors="ignore")
        msg = BytesParser(policy=email_default).parsebytes(header + body)
        if msg.is_multipart():
            for part in msg.iter_parts():
                payload = part.get_payload(decode=True)
                if payload:
                    return payload
        return b""
    return body


@router.post("/avatar")
async def upload_wechat_avatar(
    request: Request,
    authorization: str | None = Header(default=None),
):
    token = _bearer_token(authorization)
    if not token:
        return _json_resp(401, {"code": "AUTH_REQUIRED", "message": "登录态缺失，请重新登录。"})
    store = default_auth_store()
    user = store.get_user_by_token(token)
    if not user:
        return _json_resp(401, {"code": "AUTH_EXPIRED", "message": "登录已过期或已退出，请重新登录。"})

    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > _MAX_BODY_BYTES:
            return _json_resp(413, {"code": "AVATAR_TOO_LARGE", "message": "头像图片不能超过 2 MB。"})

    raw = _extract_image_bytes(request.headers.get("content-type", ""), bytes(buf))
    if not raw:
        return _json_resp(400, {"code": "EMPTY_FILE", "message": "头像文件为空。"})
    if len(raw) > _MAX_BYTES:
        return _json_resp(413, {"code": "AVATAR_TOO_LARGE", "message": "头像图片不能超过 2 MB。"})

    ext = _detect_ext(raw)
    if not ext:
        return _json_resp(400, {"code": "INVALID_IMAGE", "message": "仅支持 JPG、PNG 或 WebP 格式头像。"})

    user_id = str(user["user_id"])
    if not _USER_ID_RE.match(user_id):
        return _json_resp(400, {"code": "INVALID_USER", "message": "用户标识异常。"})

    folder = _avatar_dir()
    for old_ext in _EXT_MEDIA:
        old_path = folder / f"{user_id}.{old_ext}"
        if old_path.exists():
            old_path.unlink(missing_ok=True)
    (folder / f"{user_id}.{ext}").write_bytes(raw)

    avatar_url = f"/v1/auth/wechat/avatar/{user_id}?v={int(time.time())}"
    updated = store.update_user_profile(user_id, avatar_url=avatar_url)
    return _json_resp(200, {"avatar_url": avatar_url, "user": updated or user})


@router.get("/avatar/{user_id}")
def get_wechat_avatar(user_id: str):
    if not _USER_ID_RE.match(user_id):
        return _json_resp(404, {"code": "NOT_FOUND", "message": "头像不存在。"}, no_store=False)
    folder = _avatar_dir()
    for ext, media in _EXT_MEDIA.items():
        path = folder / f"{user_id}.{ext}"
        if path.is_file():
            return Response(
                content=path.read_bytes(),
                media_type=media,
                headers={"Cache-Control": "public, max-age=3600"},
            )
    return _json_resp(404, {"code": "NOT_FOUND", "message": "头像不存在。"}, no_store=False)
