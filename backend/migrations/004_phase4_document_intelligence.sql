-- Phase 4: Human-in-the-Loop AI Intelligence Review Columns on ai_runs
-- Preserves original immutable AI output_ref while storing verified/corrected lawyer output separately.

ALTER TABLE ai_runs ADD COLUMN IF NOT EXISTS review_status VARCHAR(40) NOT NULL DEFAULT 'unverified';
ALTER TABLE ai_runs ADD COLUMN IF NOT EXISTS reviewed_output_ref TEXT;
ALTER TABLE ai_runs ADD COLUMN IF NOT EXISTS reviewed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL;
ALTER TABLE ai_runs ADD COLUMN IF NOT EXISTS review_notes TEXT;
ALTER TABLE ai_runs ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
