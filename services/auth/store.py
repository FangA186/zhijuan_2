"""PostgreSQL / SQLite persistence for web teacher accounts and sessions."""
from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .security import (
    AuthError, SESSION_TTL_DAYS, hash_password, hash_token, new_session_token,
    now_utc, parse_identifier, to_public_account, verify_password,
)
from .sql_schema import (
    DEFAULT_SQLITE_PATH, INSERT_ACCOUNT_PG, INSERT_ACCOUNT_SQLITE,
    INSERT_SESSION_PG, INSERT_SESSION_SQLITE, PG_SCHEMA_SQL,
    SQLITE_SCHEMA_SQL, open_sqlite,
)


def _parse_ts(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(str(value))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class TeacherAuthStore:
    """Dual-backend store: PostgreSQL when DATABASE_URL is set, SQLite otherwise."""

    def __init__(self, *, dsn: str | None = None, db_path: str | Path | None = None) -> None:
        self._dsn = (dsn or "").strip() if db_path is None else ""
        self._db_path = Path(db_path) if db_path else DEFAULT_SQLITE_PATH
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        if self._dsn:
            import psycopg
            with psycopg.connect(self._dsn, connect_timeout=5) as conn:
                with conn.cursor() as cur:
                    cur.execute(PG_SCHEMA_SQL)
                conn.commit()
            return
        with open_sqlite(self._db_path) as conn:
            conn.executescript(SQLITE_SCHEMA_SQL)

    def _connect_pg(self):
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(self._dsn, row_factory=dict_row, connect_timeout=5)

    def register(
        self, *, name: str, identifier: str, password: str,
        account_type: str = "teacher", school_name: str = "", stage: str = "junior",
    ) -> tuple[dict[str, Any], str, str]:
        phone, email = parse_identifier(identifier)
        if not phone and not email:
            raise AuthError(400, "INVALID_IDENTIFIER", "请输入有效的 11 位手机号或邮箱。")
        clean_name = name.strip()[:40]
        if not clean_name:
            raise AuthError(400, "INVALID_NAME", "请输入姓名或称呼。")
        if len(password.strip()) < 8:
            raise AuthError(400, "WEAK_PASSWORD", "密码至少需要 8 位字符。")

        now = now_utc()
        expires = now + timedelta(days=SESSION_TTL_DAYS)
        user_id = f"tch_{uuid.uuid4().hex[:16]}"
        pw_hash = hash_password(password)
        raw_token, token_hash = new_session_token()
        clean_type = "school" if account_type == "school" else "teacher"
        clean_stage = stage if stage in {"primary", "junior", "senior"} else "junior"
        clean_school = school_name.strip()[:80]
        params = (user_id, phone, email, pw_hash, clean_name, clean_type, clean_school, clean_stage)

        if self._dsn:
            return self._register_pg(params, raw_token, token_hash, now, expires)
        return self._register_sqlite(params, raw_token, token_hash, now, expires)

    def _register_pg(self, params, raw_token, token_hash, now, expires) -> tuple[dict[str, Any], str, str]:
        import psycopg
        try:
            with self._connect_pg() as conn:
                row = conn.execute(INSERT_ACCOUNT_PG, (*params, now, now, now)).fetchone()
                conn.execute(INSERT_SESSION_PG, (token_hash, params[0], expires, now))
                conn.commit()
                return to_public_account(row), raw_token, expires.isoformat()
        except psycopg.errors.UniqueViolation as exc:
            raise AuthError(409, "ACCOUNT_EXISTS", "该手机号或邮箱已注册，请直接登录。") from exc

    def _register_sqlite(self, params, raw_token, token_hash, now, expires) -> tuple[dict[str, Any], str, str]:
        now_s, exp_s = now.isoformat(), expires.isoformat()
        try:
            with open_sqlite(self._db_path) as conn:
                conn.execute(INSERT_ACCOUNT_SQLITE, (*params, now_s, now_s, now_s))
                conn.execute(INSERT_SESSION_SQLITE, (token_hash, params[0], exp_s, now_s))
                row = conn.execute("SELECT * FROM teacher_accounts WHERE user_id = ?", (params[0],)).fetchone()
                return to_public_account(dict(row)), raw_token, exp_s
        except sqlite3.IntegrityError as exc:
            raise AuthError(409, "ACCOUNT_EXISTS", "该手机号或邮箱已注册，请直接登录。") from exc

    def login_password(self, *, identifier: str, password: str) -> tuple[dict[str, Any], str, str]:
        phone, email = parse_identifier(identifier)
        if not phone and not email:
            raise AuthError(400, "INVALID_IDENTIFIER", "请输入有效的 11 位手机号或邮箱。")
        col, val = ("phone", phone) if phone else ("email", email)
        now = now_utc()
        expires = now + timedelta(days=SESSION_TTL_DAYS)
        raw_token, token_hash = new_session_token()

        if self._dsn:
            with self._connect_pg() as conn:
                row = conn.execute(f"SELECT * FROM teacher_accounts WHERE {col} = %s", (val,)).fetchone()
                if not row or not verify_password(password, str(row["password_hash"])):
                    raise AuthError(401, "INVALID_CREDENTIALS", "账号或密码错误。")
                conn.execute("UPDATE teacher_accounts SET last_login_at = %s WHERE user_id = %s", (now, row["user_id"]))
                conn.execute(INSERT_SESSION_PG, (token_hash, row["user_id"], expires, now))
                conn.commit()
                return to_public_account(row), raw_token, expires.isoformat()

        now_s, exp_s = now.isoformat(), expires.isoformat()
        with open_sqlite(self._db_path) as conn:
            row = conn.execute(f"SELECT * FROM teacher_accounts WHERE {col} = ?", (val,)).fetchone()
            if not row or not verify_password(password, str(row["password_hash"])):
                raise AuthError(401, "INVALID_CREDENTIALS", "账号或密码错误。")
            conn.execute("UPDATE teacher_accounts SET last_login_at = ? WHERE user_id = ?", (now_s, row["user_id"]))
            conn.execute(INSERT_SESSION_SQLITE, (token_hash, row["user_id"], exp_s, now_s))
            return to_public_account(dict(row)), raw_token, exp_s

    def get_user_by_token(self, raw_token: str) -> dict[str, Any] | None:
        if not raw_token:
            return None
        th = hash_token(raw_token)
        if self._dsn:
            with self._connect_pg() as conn:
                sess = conn.execute("SELECT user_id, expires_at, revoked_at FROM teacher_sessions WHERE token_hash = %s", (th,)).fetchone()
                if not sess or sess["revoked_at"] is not None or _parse_ts(sess["expires_at"]) <= now_utc():
                    return None
                row = conn.execute("SELECT * FROM teacher_accounts WHERE user_id = %s", (sess["user_id"],)).fetchone()
                return to_public_account(row) if row else None

        with open_sqlite(self._db_path) as conn:
            sess = conn.execute("SELECT user_id, expires_at, revoked_at FROM teacher_sessions WHERE token_hash = ?", (th,)).fetchone()
            if not sess or sess["revoked_at"] is not None or _parse_ts(sess["expires_at"]) <= now_utc():
                return None
            row = conn.execute("SELECT * FROM teacher_accounts WHERE user_id = ?", (sess["user_id"],)).fetchone()
            return to_public_account(dict(row)) if row else None

    def revoke_session(self, raw_token: str) -> bool:
        if not raw_token:
            return False
        th = hash_token(raw_token)
        now = now_utc()
        if self._dsn:
            with self._connect_pg() as conn:
                cur = conn.execute("UPDATE teacher_sessions SET revoked_at = %s WHERE token_hash = %s AND revoked_at IS NULL", (now, th))
                conn.commit()
                return cur.rowcount > 0
        with open_sqlite(self._db_path) as conn:
            cur = conn.execute("UPDATE teacher_sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL", (now.isoformat(), th))
            return cur.rowcount > 0


def default_teacher_auth_store() -> TeacherAuthStore:
    sqlite_override = os.environ.get("ZHIJUAN_TEACHER_AUTH_DB", "").strip()
    if sqlite_override:
        return TeacherAuthStore(db_path=sqlite_override)
    dsn = os.environ.get("DATABASE_URL", "").strip()
    return TeacherAuthStore(dsn=dsn) if dsn else TeacherAuthStore(db_path=DEFAULT_SQLITE_PATH)
