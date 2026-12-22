-- Phase 7: Intelligent Legal Drafting Templates, Validation, Citation Grounding & Version Control

ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS jurisdiction VARCHAR(160) NOT NULL DEFAULT 'India - General';
ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS template_version VARCHAR(40) NOT NULL DEFAULT '2.0.0';
ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS current_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS validation_status VARCHAR(60) NOT NULL DEFAULT 'needs_information';
ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS validation_report_json TEXT NOT NULL DEFAULT '{}';
ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS source_references_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS clarification_questions_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE ai_drafts ADD COLUMN IF NOT EXISTS approved_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS draft_versions (
    version_id SERIAL PRIMARY KEY,
    draft_id INTEGER NOT NULL REFERENCES ai_drafts(draft_id) ON DELETE CASCADE,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    document_type VARCHAR(120) NOT NULL,
    version_number INTEGER NOT NULL,
    title VARCHAR(255) NOT NULL,
    draft_content TEXT NOT NULL,
    created_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    modified_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    review_status VARCHAR(60) NOT NULL DEFAULT 'draft_generated',
    approval_status VARCHAR(60) NOT NULL DEFAULT 'unverified',
    approved_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    parent_version_id INTEGER REFERENCES draft_versions(version_id) ON DELETE SET NULL,
    change_summary VARCHAR(255) NOT NULL DEFAULT 'Initial AI draft generated',
    validation_report_json TEXT NOT NULL DEFAULT '{}',
    source_references_json TEXT NOT NULL DEFAULT '[]',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    modified_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_draft_versions_draft_num
    ON draft_versions (draft_id, version_number);
