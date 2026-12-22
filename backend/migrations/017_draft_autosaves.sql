-- Phase 3C: Encrypted server-side working autosave table (separate from immutable draft_versions).
-- Additive & reversible. NEVER apply to production Neon without explicit approval & verified backup branch.

CREATE TABLE IF NOT EXISTS draft_autosaves (
    autosave_id SERIAL PRIMARY KEY,
    draft_id INTEGER NOT NULL REFERENCES ai_drafts(draft_id) ON DELETE CASCADE,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    owner_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    base_version_number INTEGER NOT NULL DEFAULT 1,
    encrypted_content TEXT NOT NULL,
    change_summary VARCHAR(255) NOT NULL DEFAULT '',
    revision_seq INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_draft_autosave_draft_owner UNIQUE (draft_id, owner_id)
);
CREATE INDEX IF NOT EXISTS ix_draft_autosaves_case_owner ON draft_autosaves (case_id, owner_id);
