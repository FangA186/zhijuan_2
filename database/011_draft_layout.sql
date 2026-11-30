-- Draft-first reference-major layout/binding revisions and file-task layout versioning.
-- Apply only to an authorized isolated database; not executed in this session.

BEGIN;

ALTER TABLE draft_first_sessions
    ADD COLUMN IF NOT EXISTS layout_revision integer NOT NULL DEFAULT 0 CHECK (layout_revision >= 0),
    ADD COLUMN IF NOT EXISTS binding_revision integer NOT NULL DEFAULT 0 CHECK (binding_revision >= 0);

ALTER TABLE draft_first_artifacts
    ADD COLUMN IF NOT EXISTS layout_revision integer,
    ADD COLUMN IF NOT EXISTS layout_hash text,
    ADD COLUMN IF NOT EXISTS binding_revision integer,
    ADD COLUMN IF NOT EXISTS binding_hash text;

CREATE TABLE IF NOT EXISTS draft_first_layout_bindings (
    session_id text NOT NULL REFERENCES draft_first_sessions(session_id) ON DELETE CASCADE,
    revision integer NOT NULL CHECK (revision > 0),
    layout_revision integer NOT NULL CHECK (layout_revision > 0),
    content_revision integer NOT NULL CHECK (content_revision > 0),
    structure_version integer NOT NULL,
    template_hashes jsonb NOT NULL CHECK (jsonb_typeof(template_hashes) = 'object'),
    strategy text NOT NULL,
    mapping jsonb NOT NULL CHECK (jsonb_typeof(mapping) = 'object'),
    check_result text NOT NULL CHECK (check_result IN ('PASS','FAIL','NEEDS_REVIEW','STALE')),
    render_assets jsonb NOT NULL CHECK (jsonb_typeof(render_assets) = 'array'),
    binding_hash char(64) NOT NULL CHECK (binding_hash ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (session_id, revision)
);

DROP TRIGGER IF EXISTS draft_first_layout_binding_immutable ON draft_first_layout_bindings;
CREATE TRIGGER draft_first_layout_binding_immutable BEFORE UPDATE OR DELETE ON draft_first_layout_bindings
FOR EACH ROW EXECUTE FUNCTION reject_draft_first_revision_mutation();

COMMIT;