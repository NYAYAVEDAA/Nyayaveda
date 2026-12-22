-- Phase 2 Advanced PLKI additive schema migration (reversible; zero changes to existing rows).
-- NOTE: Do NOT apply to production Neon without explicit approval and a verified backup branch.

ALTER TABLE plki_grants
    ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ NULL;

CREATE TABLE IF NOT EXISTS plki_case_approvals (
    approval_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    ref_id INTEGER NOT NULL REFERENCES plki_references(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    approved_by INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    status VARCHAR(30) NOT NULL DEFAULT 'approved',
    purpose VARCHAR(80) NOT NULL DEFAULT 'drafting',
    notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ NULL,
    CONSTRAINT uq_plki_case_approval_ref_rev UNIQUE (case_id, ref_id, revision, approved_by)
);
CREATE INDEX IF NOT EXISTS ix_plki_case_approvals_case_user ON plki_case_approvals (case_id, approved_by, status);

CREATE TABLE IF NOT EXISTS plki_verified_authorities (
    authority_id SERIAL PRIMARY KEY,
    title VARCHAR(300) NOT NULL,
    category VARCHAR(60) NOT NULL DEFAULT 'Act',
    citation VARCHAR(255) NOT NULL DEFAULT '',
    statute VARCHAR(255) NOT NULL DEFAULT '',
    section VARCHAR(120) NOT NULL DEFAULT '',
    jurisdiction VARCHAR(160) NOT NULL DEFAULT 'India',
    court VARCHAR(200) NOT NULL DEFAULT '',
    domain VARCHAR(100) NOT NULL DEFAULT 'General',
    status VARCHAR(40) NOT NULL DEFAULT 'pending_review',
    effective_date DATE NULL,
    superseded_by VARCHAR(255) NULL,
    official_url TEXT NULL,
    passage TEXT NOT NULL,
    verified_by INTEGER NULL REFERENCES users(user_id) ON DELETE SET NULL,
    verified_at TIMESTAMPTZ NULL,
    created_by INTEGER NULL REFERENCES users(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_plki_verified_auth_status_domain ON plki_verified_authorities (status, domain);

CREATE TABLE IF NOT EXISTS plki_research_history (
    history_id SERIAL PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    case_id INTEGER NULL REFERENCES cases(case_id) ON DELETE SET NULL,
    mode VARCHAR(40) NOT NULL DEFAULT 'research',
    query_text TEXT NOT NULL,
    sufficiency_status VARCHAR(60) NOT NULL DEFAULT 'insufficient',
    sources_count INTEGER NOT NULL DEFAULT 0,
    external_used BOOLEAN NOT NULL DEFAULT FALSE,
    saved BOOLEAN NOT NULL DEFAULT FALSE,
    result_summary_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_plki_research_history_owner ON plki_research_history (owner_id, created_at DESC);

CREATE TABLE IF NOT EXISTS plki_bookmarks (
    bookmark_id SERIAL PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ref_id INTEGER NOT NULL REFERENCES plki_references(id) ON DELETE CASCADE,
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE,
    last_viewed_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_plki_bookmark_owner_ref UNIQUE (owner_id, ref_id)
);
CREATE INDEX IF NOT EXISTS ix_plki_bookmarks_owner ON plki_bookmarks (owner_id, last_viewed_at DESC);

CREATE TABLE IF NOT EXISTS plki_drafting_styles (
    style_id SERIAL PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    firm_id INTEGER NULL REFERENCES firms(firm_id) ON DELETE SET NULL,
    name VARCHAR(200) NOT NULL,
    petition_type VARCHAR(100) NOT NULL DEFAULT 'General',
    scope VARCHAR(30) NOT NULL DEFAULT 'personal',
    consent_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    approved BOOLEAN NOT NULL DEFAULT FALSE,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    source_ref_id INTEGER NULL REFERENCES plki_references(id) ON DELETE SET NULL,
    style_profile_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_plki_styles_owner ON plki_drafting_styles (owner_id, enabled);
