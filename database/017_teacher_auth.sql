-- Teacher web accounts and session tokens (FEAT-AUTH).
BEGIN;

CREATE TABLE IF NOT EXISTS teacher_accounts (
    user_id       TEXT PRIMARY KEY,
    phone         TEXT UNIQUE,
    email         TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    name          TEXT NOT NULL,
    account_type  TEXT NOT NULL DEFAULT 'teacher' CHECK (account_type IN ('teacher', 'school')),
    school_name   TEXT NOT NULL DEFAULT '',
    stage         TEXT NOT NULL DEFAULT 'junior' CHECK (stage IN ('primary', 'junior', 'senior')),
    plan_id       TEXT NOT NULL DEFAULT 'free' CHECK (plan_id IN ('free', 'pro', 'school')),
    credits       INTEGER NOT NULL DEFAULT 30 CHECK (credits >= 0),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (phone IS NOT NULL OR email IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS teacher_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL REFERENCES teacher_accounts(user_id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_teacher_sessions_user ON teacher_sessions(user_id);

COMMIT;
