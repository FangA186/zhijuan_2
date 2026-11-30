-- Multi-paper phase 3: cross-paper comparison records and role-separated ZIP export manifests.
-- Apply only to an authorized isolated database.
BEGIN;

CREATE TABLE IF NOT EXISTS exam_batch_comparisons (
    comparison_id text PRIMARY KEY,
    run_id text NOT NULL
        REFERENCES exam_batch_runs(run_id) ON DELETE CASCADE,
    owner_id text NOT NULL DEFAULT 'local-teacher',
    stage text NOT NULL CHECK (stage IN ('draft', 'scoring')),
    status text NOT NULL CHECK (status IN ('PASS', 'FAIL', 'REVIEW')),
    item_revisions jsonb NOT NULL CHECK (jsonb_typeof(item_revisions) = 'object'),
    findings jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(findings) = 'array'),
    summary jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(summary) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS exam_batch_comparisons_run
    ON exam_batch_comparisons(run_id, stage, created_at DESC);

CREATE TABLE IF NOT EXISTS exam_batch_download_bundles (
    bundle_id text PRIMARY KEY,
    run_id text NOT NULL
        REFERENCES exam_batch_runs(run_id) ON DELETE CASCADE,
    owner_id text NOT NULL DEFAULT 'local-teacher',
    audience text NOT NULL CHECK (audience IN ('student', 'teacher')),
    selected_items jsonb NOT NULL CHECK (jsonb_typeof(selected_items) = 'array'),
    zip_sha256 char(64) NOT NULL CHECK (zip_sha256 ~ '^[0-9a-f]{64}$'),
    byte_length bigint NOT NULL CHECK (byte_length >= 0),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS exam_batch_download_bundles_run
    ON exam_batch_download_bundles(run_id, audience, created_at DESC);

COMMIT;
