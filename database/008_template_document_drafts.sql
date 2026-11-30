BEGIN;

CREATE TABLE IF NOT EXISTS exam_template_document_drafts (
    template_id text PRIMARY KEY REFERENCES exam_templates(template_id),
    draft_version bigint NOT NULL DEFAULT 1 CHECK (draft_version > 0),
    document jsonb NOT NULL CHECK (jsonb_typeof(document) = 'object'),
    parse_base_version bigint NOT NULL DEFAULT 0 CHECK (parse_base_version >= 0),
    confirmed_template_version integer,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS exam_template_document_sources (
    template_id text PRIMARY KEY REFERENCES exam_templates(template_id),
    source_revision text NOT NULL,
    source_bundle jsonb CHECK (source_bundle IS NULL OR jsonb_typeof(source_bundle) = 'object'),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS exam_template_private_answers (
    template_id text NOT NULL REFERENCES exam_templates(template_id),
    draft_version bigint NOT NULL CHECK (draft_version > 0),
    answers jsonb NOT NULL CHECK (jsonb_typeof(answers) = 'object'),
    PRIMARY KEY (template_id, draft_version)
);

COMMIT;
