"""SQLite connection, schema initialization, and public user projection."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = REPO_ROOT / ".runtime" / "wechat_auth.sqlite3"
PLAN_LABELS = {"free": "体验版", "pro": "专业版", "school": "学校版"}

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS wechat_users (
    user_id TEXT PRIMARY KEY,
    openid TEXT UNIQUE NOT NULL,
    unionid TEXT,
    nickname TEXT NOT NULL,
    avatar_url TEXT NOT NULL,
    school_name TEXT NOT NULL,
    stage TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    credits INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_login_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wechat_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    session_key TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_wechat_sessions_user ON wechat_sessions(user_id);
"""


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def to_public_user(row: sqlite3.Row) -> dict[str, Any]:
    plan_id = str(row["plan_id"] or "free")
    return {
        "user_id": row["user_id"],
        "name": row["nickname"],
        "avatar_url": row["avatar_url"],
        "school_name": row["school_name"],
        "stage": row["stage"],
        "plan_id": plan_id,
        "plan_label": PLAN_LABELS.get(plan_id, "体验版"),
        "credits": int(row["credits"]),
        "has_wechat": True,
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


@contextmanager
def open_db(db_path: Path) -> Iterator[sqlite3.Connection]:
    parent = db_path.parent
    parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(parent, 0o700)
    except OSError:
        pass
    with closing(sqlite3.connect(str(db_path), timeout=10.0)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            os.chmod(db_path, 0o600)
        except OSError:
            pass
        with conn:
            yield conn


def init_schema(db_path: Path) -> None:
    with open_db(db_path) as conn:
        conn.executescript(_SCHEMA_SQL)
