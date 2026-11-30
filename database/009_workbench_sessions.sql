BEGIN;

CREATE TABLE IF NOT EXISTS workbench_sessions (
    session_id text PRIMARY KEY,
    exam_id text NOT NULL,
    title text NOT NULL,
    version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
    snapshot jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(snapshot) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS workbench_one_current_session
    ON workbench_sessions(exam_id) WHERE exam_id = 'current';

CREATE TABLE IF NOT EXISTS workbench_messages (
    message_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    target_version bigint NOT NULL,
    request_hash text NOT NULL,
    message jsonb NOT NULL CHECK (jsonb_typeof(message) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workbench_commands (
    command_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    target_version bigint NOT NULL,
    status text NOT NULL CHECK (status IN ('PENDING','APPLIED','REJECTED','CONFLICT','FAILED','UNKNOWN')),
    before_snapshot jsonb,
    after_snapshot jsonb,
    result jsonb NOT NULL CHECK (jsonb_typeof(result) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workbench_files (
    file_id text PRIMARY KEY,
    session_id text NOT NULL REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('original','blank','generated')),
    version bigint,
    file jsonb NOT NULL CHECK (jsonb_typeof(file) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now()
);

COMMIT;
