-- Multi-paper phase 2: durable batch runs, child sessions, token budget ledger and outbox.
-- Apply only to an authorized isolated database.
BEGIN;

CREATE TABLE IF NOT EXISTS exam_batch_runs (
    run_id text PRIMARY KEY,
    manifest_id text NOT NULL
        REFERENCES exam_batch_manifests(manifest_id) ON DELETE CASCADE,
    source_session_id text NOT NULL
        REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    owner_id text NOT NULL DEFAULT 'local-teacher',
    mode text NOT NULL CHECK (mode IN ('parallel_ab', 'unit_series')),
    manifest_revision integer NOT NULL CHECK (manifest_revision > 0),
    confirmation_nonce text NOT NULL CHECK (length(btrim(confirmation_nonce)) BETWEEN 1 AND 128),
    manifest_hash char(64) NOT NULL CHECK (manifest_hash ~ '^[0-9a-f]{64}$'),
    status text NOT NULL DEFAULT 'QUEUED' CHECK (status IN (
        'QUEUED', 'BLUEPRINTING', 'RUNNING', 'PAUSED_BUDGET',
        'RECONCILING', 'COMPLETED', 'PARTIAL_FAILED', 'FAILED', 'CANCELLED'
    )),
    frozen_manifest jsonb NOT NULL CHECK (jsonb_typeof(frozen_manifest) = 'object'),
    frozen_material_refs jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(frozen_material_refs) = 'object'),
    shared_blueprint jsonb
        CHECK (shared_blueprint IS NULL OR jsonb_typeof(shared_blueprint) = 'object'),
    blueprint_status text NOT NULL DEFAULT 'NOT_APPLICABLE' CHECK (blueprint_status IN (
        'NOT_APPLICABLE', 'PENDING', 'RUNNING', 'RECONCILING', 'READY', 'FAILED'
    )),
    blueprint_job_id text,
    blueprint_error text,
    budget_tokens_limit bigint NOT NULL CHECK (budget_tokens_limit > 0),
    settled_tokens bigint NOT NULL DEFAULT 0 CHECK (settled_tokens >= 0),
    reserved_tokens bigint NOT NULL DEFAULT 0 CHECK (reserved_tokens >= 0),
    cancel_requested boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (manifest_id, manifest_revision, confirmation_nonce)
);

CREATE INDEX IF NOT EXISTS exam_batch_runs_source
    ON exam_batch_runs(source_session_id, created_at DESC);
CREATE INDEX IF NOT EXISTS exam_batch_runs_owner
    ON exam_batch_runs(owner_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS exam_batch_run_items (
    item_id text PRIMARY KEY,
    run_id text NOT NULL
        REFERENCES exam_batch_runs(run_id) ON DELETE CASCADE,
    row_id text NOT NULL,
    position integer NOT NULL CHECK (position >= 0),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 100),
    variant_label text,
    child_session_id text NOT NULL UNIQUE
        REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    frozen_input jsonb NOT NULL CHECK (jsonb_typeof(frozen_input) = 'object'),
    status text NOT NULL DEFAULT 'PENDING' CHECK (status IN (
        'PENDING', 'QUEUED', 'RUNNING', 'RECONCILING',
        'COMPLETED', 'FAILED', 'PAUSED_BUDGET', 'CANCELLED'
    )),
    current_job_id text,
    attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    settled_tokens bigint NOT NULL DEFAULT 0 CHECK (settled_tokens >= 0),
    reserved_tokens bigint NOT NULL DEFAULT 0 CHECK (reserved_tokens >= 0),
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (run_id, position),
    UNIQUE (run_id, row_id)
);

CREATE INDEX IF NOT EXISTS exam_batch_run_items_run
    ON exam_batch_run_items(run_id, position);

CREATE TABLE IF NOT EXISTS exam_batch_budget_reservations (
    reservation_id text PRIMARY KEY,
    run_id text NOT NULL
        REFERENCES exam_batch_runs(run_id) ON DELETE CASCADE,
    item_id text
        REFERENCES exam_batch_run_items(item_id) ON DELETE CASCADE,
    stage text NOT NULL CHECK (stage IN ('blueprint', 'draft_generation', 'repair', 'other')),
    status text NOT NULL CHECK (status IN ('RESERVED', 'SETTLED', 'RECONCILING', 'RELEASED')),
    reserved_tokens bigint NOT NULL CHECK (reserved_tokens > 0),
    settled_tokens bigint CHECK (settled_tokens IS NULL OR settled_tokens >= 0),
    receipt_id text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS exam_batch_budget_run
    ON exam_batch_budget_reservations(run_id, status);

CREATE TABLE IF NOT EXISTS exam_batch_outbox (
    dispatch_key text PRIMARY KEY,
    run_id text NOT NULL
        REFERENCES exam_batch_runs(run_id) ON DELETE CASCADE,
    item_id text
        REFERENCES exam_batch_run_items(item_id) ON DELETE CASCADE,
    stage text NOT NULL CHECK (stage IN ('blueprint', 'item_generation')),
    status text NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'DISPATCHED', 'DONE', 'CANCELLED')),
    attempt integer NOT NULL DEFAULT 1 CHECK (attempt > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS exam_batch_outbox_pending
    ON exam_batch_outbox(status, created_at);

COMMIT;
