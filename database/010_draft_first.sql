-- Draft-first workflow. Apply only to an authorized isolated database.
BEGIN;

CREATE TABLE IF NOT EXISTS draft_first_sessions (
    session_id text PRIMARY KEY REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    mode text NOT NULL CHECK (mode = 'draft_first_v1'),
    spec jsonb NOT NULL CHECK (jsonb_typeof(spec) = 'object'),
    content_revision integer NOT NULL DEFAULT 0 CHECK (content_revision >= 0),
    scoring_revision integer NOT NULL DEFAULT 0 CHECK (scoring_revision >= 0),
    legacy_snapshot jsonb NOT NULL CHECK (jsonb_typeof(legacy_snapshot) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS draft_first_content_revisions (
    session_id text NOT NULL REFERENCES draft_first_sessions(session_id) ON DELETE CASCADE,
    revision integer NOT NULL CHECK (revision > 0),
    base_revision integer,
    document jsonb NOT NULL CHECK (jsonb_typeof(document) = 'object'),
    content_hash char(64) NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (session_id, revision)
);

CREATE TABLE IF NOT EXISTS draft_first_scoring_revisions (
    session_id text NOT NULL REFERENCES draft_first_sessions(session_id) ON DELETE CASCADE,
    revision integer NOT NULL CHECK (revision > 0),
    content_revision integer NOT NULL CHECK (content_revision > 0),
    plan jsonb NOT NULL CHECK (jsonb_typeof(plan) = 'object'),
    plan_hash char(64) NOT NULL CHECK (plan_hash ~ '^[0-9a-f]{64}$'),
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (session_id, revision)
);

CREATE TABLE IF NOT EXISTS draft_first_operations (
    operation_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES draft_first_sessions(session_id) ON DELETE CASCADE,
    intent text NOT NULL CHECK (intent IN ('ASK','MODIFY','SCORING')),
    status text NOT NULL CHECK (status IN ('QUEUED','RUNNING','PROPOSED','COMPLETED','STALE','FAILED','RECONCILING')),
    base_content_revision integer NOT NULL CHECK (base_content_revision > 0),
    base_scoring_revision integer NOT NULL CHECK (base_scoring_revision >= 0),
    request_hash char(64) NOT NULL CHECK (request_hash ~ '^[0-9a-f]{64}$'),
    proposal jsonb,
    result jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS draft_first_reviews (
    review_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES draft_first_sessions(session_id) ON DELETE CASCADE,
    content_revision integer NOT NULL CHECK (content_revision > 0),
    scoring_revision integer NOT NULL CHECK (scoring_revision >= 0),
    status text NOT NULL CHECK (status IN ('PASS','FAIL','REVIEW')),
    report jsonb NOT NULL CHECK (jsonb_typeof(report) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS draft_first_confirmations (
    confirmation_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES draft_first_sessions(session_id) ON DELETE CASCADE,
    content_revision integer NOT NULL CHECK (content_revision > 0),
    scoring_revision integer,
    scoring_not_applicable boolean NOT NULL DEFAULT false,
    requirements_revision integer NOT NULL CHECK (requirements_revision > 0),
    layout_version text NOT NULL,
    review_snapshot jsonb NOT NULL CHECK (jsonb_typeof(review_snapshot) = 'array'),
    dispositions jsonb NOT NULL CHECK (jsonb_typeof(dispositions) = 'array'),
    status text NOT NULL CHECK (status IN ('CONFIRMED','SUPERSEDED')),
    created_at timestamptz NOT NULL DEFAULT now(),
    superseded_at timestamptz
);

CREATE TABLE IF NOT EXISTS draft_first_artifacts (
    artifact_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES draft_first_sessions(session_id) ON DELETE CASCADE,
    job_id text NOT NULL,
    kind text NOT NULL,
    audience text NOT NULL CHECK (audience IN ('student','teacher')),
    status text NOT NULL CHECK (status IN ('QUEUED','BUILDING','READY','FAILED','STALE')),
    content_revision integer NOT NULL CHECK (content_revision > 0),
    scoring_revision integer,
    confirmation_id text,
    storage_key text,
    media_type text,
    byte_length bigint CHECK (byte_length IS NULL OR byte_length >= 0),
    sha256 char(64) CHECK (sha256 IS NULL OR sha256 ~ '^[0-9a-f]{64}$'),
    error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS draft_first_artifacts_session ON draft_first_artifacts(session_id, created_at);

CREATE OR REPLACE FUNCTION reject_draft_first_revision_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'draft-first revisions are append-only';
END;
$$;
DROP TRIGGER IF EXISTS draft_first_content_immutable ON draft_first_content_revisions;
CREATE TRIGGER draft_first_content_immutable BEFORE UPDATE OR DELETE ON draft_first_content_revisions
FOR EACH ROW EXECUTE FUNCTION reject_draft_first_revision_mutation();
DROP TRIGGER IF EXISTS draft_first_scoring_immutable ON draft_first_scoring_revisions;
CREATE TRIGGER draft_first_scoring_immutable BEFORE UPDATE OR DELETE ON draft_first_scoring_revisions
FOR EACH ROW EXECUTE FUNCTION reject_draft_first_revision_mutation();

COMMIT;
