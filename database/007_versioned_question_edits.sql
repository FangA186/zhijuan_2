-- Local PostgreSQL candidate edits. Apply only to the agreed isolated database.
BEGIN;

ALTER TABLE generation_job_results
    ADD COLUMN IF NOT EXISTS revision integer NOT NULL DEFAULT 1 CHECK (revision > 0);

CREATE TABLE IF NOT EXISTS generation_job_result_revisions (
    job_id text NOT NULL,
    slot_id text NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    content_hash char(64) NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    candidate jsonb NOT NULL CHECK (jsonb_typeof(candidate) = 'object'),
    validation jsonb NOT NULL CHECK (jsonb_typeof(validation) = 'object'),
    origin text NOT NULL CHECK (origin IN ('generated', 'teacher_edit')),
    archived_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, slot_id, revision)
);

CREATE OR REPLACE FUNCTION reject_question_revision_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'question revisions are append-only';
END;
$$;

DROP TRIGGER IF EXISTS generation_job_result_revisions_immutable
    ON generation_job_result_revisions;
CREATE TRIGGER generation_job_result_revisions_immutable
    BEFORE UPDATE OR DELETE ON generation_job_result_revisions
    FOR EACH ROW EXECUTE FUNCTION reject_question_revision_mutation();

COMMIT;
