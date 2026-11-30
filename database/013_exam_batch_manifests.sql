-- Multi-paper phase 1: editable batch manifests bound to a source workbench session.
-- Apply only to an authorized isolated database.
BEGIN;

CREATE TABLE IF NOT EXISTS exam_batch_manifests (
    manifest_id text PRIMARY KEY,
    source_session_id text NOT NULL UNIQUE
        REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    owner_id text NOT NULL DEFAULT 'local-teacher',
    mode text NOT NULL CHECK (mode IN ('parallel_ab', 'unit_series')),
    status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'CLEARED')),
    manifest_revision integer NOT NULL DEFAULT 1 CHECK (manifest_revision > 0),
    common_values jsonb NOT NULL CHECK (jsonb_typeof(common_values) = 'object'),
    source_epoch char(64) NOT NULL CHECK (source_epoch ~ '^[0-9a-f]{64}$'),
    source_state jsonb NOT NULL CHECK (jsonb_typeof(source_state) = 'object'),
    curriculum_selection_hash char(64),
    template_ref jsonb,
    prefill_origin jsonb,
    manifest_hash char(64) NOT NULL CHECK (manifest_hash ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS exam_batch_manifests_owner
    ON exam_batch_manifests(owner_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS exam_batch_manifest_rows (
    row_id text PRIMARY KEY,
    manifest_id text NOT NULL
        REFERENCES exam_batch_manifests(manifest_id) ON DELETE CASCADE,
    position integer NOT NULL CHECK (position >= 0),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 100),
    variant_label text,
    scope_node_ids jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(scope_node_ids) = 'array'),
    derived_selection jsonb
        CHECK (derived_selection IS NULL OR jsonb_typeof(derived_selection) = 'object'),
    overrides jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(overrides) = 'object'),
    validation_issues jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(validation_issues) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (manifest_id, position)
);

CREATE INDEX IF NOT EXISTS exam_batch_manifest_rows_manifest
    ON exam_batch_manifest_rows(manifest_id, position);

COMMIT;
