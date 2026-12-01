"""Password hashing, token helpers, identifier validation, and public user projection."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timezone
from typing import Any, Mapping

SESSION_COOKIE_NAME = "zhijuan_session"
SESSION_TTL_DAYS = 30
PLAN_LABELS = {"free": "体验版", "pro": "专业教师版", "school": "学校 / 教研组版"}

_PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32


class AuthError(Exception):
    """Structured auth failure mapped cleanly to HTTP responses."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    parts = (stored_hash or "").split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False
    actual = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=len(expected),
    )
    return hmac.compare_digest(actual, expected)


def new_session_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def parse_identifier(raw: str) -> tuple[str | None, str | None]:
    text = (raw or "").strip()
    if _PHONE_RE.match(text):
        return text, None
    if _EMAIL_RE.match(text):
        return None, text.lower()
    return None, None


def to_public_account(row: Mapping[str, Any]) -> dict[str, Any]:
    plan_id = str(row["plan_id"] or "free")
    return {
        "user_id": str(row["user_id"]),
        "name": str(row["name"]),
        "phone": str(row["phone"] or ""),
        "email": str(row["email"] or ""),
        "account_type": "school" if row["account_type"] == "school" else "teacher",
        "school_name": str(row["school_name"] or ""),
        "stage": str(row["stage"] or "junior"),
        "plan_id": plan_id,
        "plan_label": PLAN_LABELS.get(plan_id, "体验版"),
        "credits": max(0, int(row["credits"])),
    }
