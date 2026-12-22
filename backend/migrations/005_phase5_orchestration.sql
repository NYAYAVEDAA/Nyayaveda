-- Phase 5: Central Multi-Agent Orchestration State & History Table

CREATE TABLE IF NOT EXISTS orchestration_runs (
    orchestration_id SERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    requested_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    user_request TEXT NOT NULL,
    detected_intent VARCHAR(120) NOT NULL DEFAULT 'full_analysis',
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    execution_plan_json TEXT NOT NULL DEFAULT '[]',
    shared_context_json TEXT NOT NULL DEFAULT '{}',
    validation_report_json TEXT NOT NULL DEFAULT '{}',
    consolidated_output_json TEXT,
    error_summary TEXT,
    review_status VARCHAR(40) NOT NULL DEFAULT 'unverified',
    approved_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    review_notes TEXT,
    approved_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_orchestration_case_status
    ON orchestration_runs (case_id, status);
