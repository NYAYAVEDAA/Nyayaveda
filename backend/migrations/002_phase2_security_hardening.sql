-- Phase 2 Security Hardening Migration (PostgreSQL / SQLite compatible idempotent DDL)
-- Adds token revocation versioning, OTP lockout & verification timestamps,
-- AI report source document ACL tracking, and authorization query indexes.

ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 1;

ALTER TABLE lawyer_onboarding ADD COLUMN IF NOT EXISTS otp_attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE lawyer_onboarding ADD COLUMN IF NOT EXISTS otp_locked_until TIMESTAMPTZ NULL;
ALTER TABLE lawyer_onboarding ADD COLUMN IF NOT EXISTS verified_at TIMESTAMPTZ NULL;

ALTER TABLE case_reports ADD COLUMN IF NOT EXISTS source_doc_ids TEXT NOT NULL DEFAULT '[]';

CREATE INDEX IF NOT EXISTS ix_firm_members_firm_user_status
    ON firm_members (firm_id, user_id, status);

CREATE INDEX IF NOT EXISTS ix_case_members_case_user_status
    ON case_members (case_id, user_id, access_status);

CREATE INDEX IF NOT EXISTS ix_doc_perms_doc_user_view
    ON document_permissions (document_id, user_id, can_view);

CREATE INDEX IF NOT EXISTS ix_note_perms_note_user_view
    ON note_permissions (note_id, user_id, can_view);

CREATE INDEX IF NOT EXISTS ix_onboarding_user_status
    ON lawyer_onboarding (user_id, approval_status);

CREATE INDEX IF NOT EXISTS ix_audit_logs_timestamp
    ON audit_logs (timestamp);
