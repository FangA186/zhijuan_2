"""SQLite and PostgreSQL schema bootstrap for teacher accounts and sessions."""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = REPO_ROOT / ".runtime" / "teacher_auth.sqlite3"

SQLITE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS teacher_accounts (
    user_id       TEXT PRIMARY KEY,
    phone         TEXT UNIQUE,
    email         TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    name          TEXT NOT NULL,
    account_type  TEXT NOT NULL DEFAULT 'teacher',
    school_name   TEXT NOT NULL DEFAULT '',
    stage         TEXT NOT NULL DEFAULT 'junior',
    plan_id       TEXT NOT NULL DEFAULT 'free',
    credits       INTEGER NOT NULL DEFAULT 30,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL,
    last_login_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teacher_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_teacher_sessions_user ON teacher_sessions(user_id);
"""

PG_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS teacher_accounts (
    user_id       TEXT PRIMARY KEY,
    phone         TEXT UNIQUE,
    email         TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    name          TEXT NOT NULL,
    account_type  TEXT NOT NULL DEFAULT 'teacher',
    school_name   TEXT NOT NULL DEFAULT '',
    stage         TEXT NOT NULL DEFAULT 'junior',
    plan_id       TEXT NOT NULL DEFAULT 'free',
    credits       INTEGER NOT NULL DEFAULT 30,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS teacher_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL REFERENCES teacher_accounts(user_id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_teacher_sessions_user ON teacher_sessions(user_id);
"""


INSERT_ACCOUNT_PG = """
INSERT INTO teacher_accounts
  (user_id, phone, email, password_hash, name, account_type, school_name, stage, plan_id, credits, created_at, updated_at, last_login_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'free', 30, %s, %s, %s)
RETURNING *
"""
INSERT_SESSION_PG = "INSERT INTO teacher_sessions (token_hash, user_id, expires_at, revoked_at, created_at) VALUES (%s, %s, %s, NULL, %s)"
INSERT_ACCOUNT_SQLITE = """
INSERT INTO teacher_accounts
  (user_id, phone, email, password_hash, name, account_type, school_name, stage, plan_id, credits, created_at, updated_at, last_login_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'free', 30, ?, ?, ?)
"""
INSERT_SESSION_SQLITE = "INSERT INTO teacher_sessions (token_hash, user_id, expires_at, revoked_at, created_at) VALUES (?, ?, ?, NULL, ?)"


@contextmanager
def open_sqlite(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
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
