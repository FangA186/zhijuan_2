"""SQLite-backed user & custom login session store for WeChat Mini Program."""
from __future__ import annotations

import os
import secrets
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .schema import DEFAULT_DB_PATH, hash_token, init_schema, now_utc, open_db, to_public_user


class WeChatAuthStore:
    """Thread-safe per-operation SQLite persistence for WeChat users and sessions."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        init_schema(self.db_path)

    def upsert_user_and_create_session(
        self,
        *,
        openid: str,
        unionid: str,
        session_key: str,
        nickname: str | None = None,
        avatar_url: str | None = None,
        ttl_days: int = 30,
    ) -> tuple[dict[str, Any], str, str, bool]:
        now = now_utc()
        now_s = now.isoformat()
        expires_s = (now + timedelta(days=ttl_days)).isoformat()
        clean_nick = (nickname or "").strip()[:40]
        clean_avatar = (avatar_url or "").strip()[:500]
        raw_token = secrets.token_urlsafe(32)
        token_hash = hash_token(raw_token)

        with open_db(self.db_path) as conn:
            existing = conn.execute("SELECT * FROM wechat_users WHERE openid = ?", (openid,)).fetchone()
            is_new = existing is None
            if existing is None:
                user_id = f"wxu_{uuid.uuid4().hex[:16]}"
                conn.execute(
                    """
                    INSERT INTO wechat_users (
                        user_id, openid, unionid, nickname, avatar_url,
                        school_name, stage, plan_id, credits,
                        created_at, updated_at, last_login_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id, openid, unionid, clean_nick or "微信教师", clean_avatar,
                        "", "junior", "free", 30, now_s, now_s, now_s,
                    ),
                )
            else:
                user_id = str(existing["user_id"])
                next_unionid = unionid or str(existing["unionid"] or "")
                next_nick = clean_nick or str(existing["nickname"])
                next_avatar = clean_avatar or str(existing["avatar_url"])
                conn.execute(
                    """
                    UPDATE wechat_users
                    SET unionid = ?, nickname = ?, avatar_url = ?, updated_at = ?, last_login_at = ?
                    WHERE user_id = ?
                    """,
                    (next_unionid, next_nick, next_avatar, now_s, now_s, user_id),
                )

            conn.execute(
                """
                INSERT INTO wechat_sessions (token_hash, user_id, session_key, expires_at, revoked_at, created_at)
                VALUES (?, ?, ?, ?, NULL, ?)
                """,
                (token_hash, user_id, session_key, expires_s, now_s),
            )
            row = conn.execute("SELECT * FROM wechat_users WHERE user_id = ?", (user_id,)).fetchone()
            assert row is not None
            return to_public_user(row), raw_token, expires_s, is_new

    def get_user_by_token(self, raw_token: str) -> dict[str, Any] | None:
        if not raw_token:
            return None
        with open_db(self.db_path) as conn:
            sess = conn.execute(
                "SELECT user_id, expires_at, revoked_at FROM wechat_sessions WHERE token_hash = ?",
                (hash_token(raw_token),),
            ).fetchone()
            if not sess or sess["revoked_at"] is not None:
                return None
            if datetime.fromisoformat(str(sess["expires_at"])) <= now_utc():
                return None
            user = conn.execute("SELECT * FROM wechat_users WHERE user_id = ?", (sess["user_id"],)).fetchone()
            return to_public_user(user) if user else None

    def update_user_profile(
        self,
        user_id: str,
        *,
        name: str | None = None,
        school_name: str | None = None,
        stage: str | None = None,
        avatar_url: str | None = None,
    ) -> dict[str, Any] | None:
        fields: list[str] = []
        values: list[Any] = []
        if name is not None and name.strip():
            fields.append("nickname = ?")
            values.append(name.strip()[:40])
        if school_name is not None:
            fields.append("school_name = ?")
            values.append(school_name.strip()[:80])
        if stage in {"primary", "junior", "senior"}:
            fields.append("stage = ?")
            values.append(stage)
        if avatar_url is not None:
            fields.append("avatar_url = ?")
            values.append(avatar_url.strip()[:500])

        with open_db(self.db_path) as conn:
            if fields:
                fields.append("updated_at = ?")
                values.append(now_utc().isoformat())
                values.append(user_id)
                conn.execute(f"UPDATE wechat_users SET {', '.join(fields)} WHERE user_id = ?", tuple(values))
            row = conn.execute("SELECT * FROM wechat_users WHERE user_id = ?", (user_id,)).fetchone()
            return to_public_user(row) if row else None

    def revoke_session(self, raw_token: str) -> bool:
        if not raw_token:
            return False
        with open_db(self.db_path) as conn:
            cur = conn.execute(
                "UPDATE wechat_sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL",
                (now_utc().isoformat(), hash_token(raw_token)),
            )
            return cur.rowcount > 0


def default_auth_store() -> WeChatAuthStore:
    override = os.environ.get("ZHIJUAN_WECHAT_AUTH_DB", "").strip()
    return WeChatAuthStore(override or DEFAULT_DB_PATH)
