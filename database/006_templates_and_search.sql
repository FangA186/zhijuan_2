BEGIN;

CREATE TABLE IF NOT EXISTS exam_templates (
    template_id text PRIMARY KEY,
    current_version integer NOT NULL CHECK (current_version > 0),
    source_kind text NOT NULL CHECK (source_kind IN ('upload', 'search')),
    search_job_id text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS exam_template_versions (
    template_id text NOT NULL REFERENCES exam_templates(template_id),
    template_version integer NOT NULL CHECK (template_version > 0),
    structure_version integer NOT NULL CHECK (structure_version > 0),
    snapshot jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (template_id, template_version)
);

CREATE TABLE IF NOT EXISTS exam_template_confirmations (
    confirmation_id text PRIMARY KEY,
    template_id text NOT NULL,
    template_version integer NOT NULL,
    structure_version integer NOT NULL,
    target_region jsonb NOT NULL,
    source_region jsonb,
    curriculum jsonb NOT NULL,
    purpose text NOT NULL,
    corrections_version integer NOT NULL,
    corrections jsonb NOT NULL,
    acknowledge_region_difference boolean NOT NULL DEFAULT false,
    source_completeness_acknowledged boolean NOT NULL DEFAULT false,
    confirmed_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (template_id, template_version)
        REFERENCES exam_template_versions(template_id, template_version)
);

CREATE INDEX IF NOT EXISTS exam_template_versions_current_idx
    ON exam_template_versions (template_id, template_version DESC);
CREATE INDEX IF NOT EXISTS exam_templates_search_job_idx
    ON exam_templates (search_job_id) WHERE search_job_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS exam_template_confirmations_context_idx
    ON exam_template_confirmations (template_id, template_version, confirmed_at DESC);

CREATE TABLE IF NOT EXISTS exam_template_current_selection (
    selection_key text PRIMARY KEY CHECK (selection_key = 'current'),
    confirmation_id text NOT NULL REFERENCES exam_template_confirmations(confirmation_id),
    snapshot jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS exam_template_search_counters (
    job_id text PRIMARY KEY,
    searches integer NOT NULL DEFAULT 0 CHECK (searches BETWEEN 0 AND 4),
    reads integer NOT NULL DEFAULT 0 CHECK (reads BETWEEN 0 AND 10),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS exam_template_search_tool_calls (
    job_id text NOT NULL,
    call_id text NOT NULL,
    tool_kind text NOT NULL CHECK (tool_kind IN ('search', 'read')),
    provider text NOT NULL,
    status text NOT NULL CHECK (status IN ('STARTED', 'SUCCEEDED', 'FAILED', 'UNKNOWN', 'CANCELLED')),
    provider_request_id text,
    usage jsonb NOT NULL DEFAULT '{}'::jsonb,
    safe_result jsonb NOT NULL DEFAULT '{}'::jsonb,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    PRIMARY KEY (job_id, call_id)
);

CREATE INDEX IF NOT EXISTS exam_template_search_calls_job_idx
    ON exam_template_search_tool_calls (job_id, started_at);

CREATE INDEX IF NOT EXISTS generation_jobs_template_search_request_idx
    ON generation_jobs ((snapshot->>'request_key'))
    WHERE snapshot->>'job_kind' = 'template_search';

COMMIT;
