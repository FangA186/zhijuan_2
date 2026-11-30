-- Step-1 Paper List Groups & mixed_groups multi-batch support.
BEGIN;

CREATE TABLE IF NOT EXISTS exam_paper_list_groups (
    group_id text PRIMARY KEY,
    source_session_id text NOT NULL
        REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    owner_id text NOT NULL DEFAULT 'local-teacher',
    position integer NOT NULL CHECK (position >= 0),
    mode text NOT NULL CHECK (mode IN ('single', 'parallel', 'unit_series')),
    paper_count integer NOT NULL CHECK (paper_count >= 1),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 120),
    curriculum_selection jsonb
        CHECK (curriculum_selection IS NULL OR jsonb_typeof(curriculum_selection) = 'object'),
    unit_node_ids jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(unit_node_ids) = 'array'),
    unit_summaries jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(unit_summaries) = 'array'),
    reference_file jsonb
        CHECK (reference_file IS NULL OR jsonb_typeof(reference_file) = 'object'),
    attachments jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(attachments) = 'array'),
    prompt_text text NOT NULL DEFAULT '',
    group_settings jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(group_settings) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_session_id, position)
);

CREATE INDEX IF NOT EXISTS exam_paper_list_groups_session
    ON exam_paper_list_groups(source_session_id, position);

ALTER TABLE exam_batch_manifest_rows ADD COLUMN IF NOT EXISTS group_id text;
ALTER TABLE exam_batch_manifest_rows ADD COLUMN IF NOT EXISTS group_mode text;
ALTER TABLE exam_batch_run_items ADD COLUMN IF NOT EXISTS group_id text;
ALTER TABLE exam_batch_comparisons ADD COLUMN IF NOT EXISTS group_id text;

ALTER TABLE exam_batch_manifests DROP CONSTRAINT IF EXISTS exam_batch_manifests_mode_check;
ALTER TABLE exam_batch_manifests ADD CONSTRAINT exam_batch_manifests_mode_check
    CHECK (mode IN ('parallel_ab', 'unit_series', 'mixed_groups'));

ALTER TABLE exam_batch_runs DROP CONSTRAINT IF EXISTS exam_batch_runs_mode_check;
ALTER TABLE exam_batch_runs ADD CONSTRAINT exam_batch_runs_mode_check
    CHECK (mode IN ('parallel_ab', 'unit_series', 'mixed_groups'));

COMMIT;
