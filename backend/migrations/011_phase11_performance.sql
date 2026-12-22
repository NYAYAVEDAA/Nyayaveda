-- Phase 11: Performance Indexes & Reliable Background Job Queue

CREATE TABLE IF NOT EXISTS background_jobs (
    job_id SERIAL PRIMARY KEY,
    job_type VARCHAR(80) NOT NULL,
    dedup_key VARCHAR(180) UNIQUE,
    payload_json TEXT NOT NULL DEFAULT '{}',
    status VARCHAR(30) NOT NULL DEFAULT 'queued',
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    last_error TEXT,
    result_summary TEXT,
    created_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    scheduled_for TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_bg_jobs_status_sched ON background_jobs (status, scheduled_for);

-- Composite performance indexes for hot paths (Dashboard, Docs, AI Runs, Drafts, Audit Logs)
CREATE INDEX IF NOT EXISTS ix_cases_owner_status_updated ON cases (owner_id, status, updated_at DESC);
CREATE INDEX IF NOT EXISTS ix_documents_case_uploaded ON documents (case_id, uploaded_at DESC);
CREATE INDEX IF NOT EXISTS ix_ai_runs_case_agent_status ON ai_runs (case_id, agent, status);
CREATE INDEX IF NOT EXISTS ix_ai_drafts_case_updated ON ai_drafts (case_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS ix_audit_logs_user_action_ts ON audit_logs (user_id, action, timestamp DESC);
