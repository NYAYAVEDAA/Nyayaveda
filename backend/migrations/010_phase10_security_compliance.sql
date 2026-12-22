-- Phase 10: User Sessions, Refresh Token Rotation, DPDP Privacy Consents, DSR & Breach Register

CREATE TABLE IF NOT EXISTS user_sessions (
    session_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    refresh_token_jti VARCHAR(80) NOT NULL UNIQUE,
    previous_jti VARCHAR(80),
    ip_address VARCHAR(255),
    user_agent VARCHAR(512),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_suspicious BOOLEAN NOT NULL DEFAULT FALSE,
    revoked_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_user_sessions_user_active ON user_sessions (user_id, is_active);

CREATE TABLE IF NOT EXISTS privacy_consents (
    consent_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    notice_version VARCHAR(40) NOT NULL,
    purpose VARCHAR(80) NOT NULL,
    granted BOOLEAN NOT NULL DEFAULT TRUE,
    ip_address VARCHAR(255),
    granted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_privacy_consents_user_purpose ON privacy_consents (user_id, purpose);

CREATE TABLE IF NOT EXISTS data_subject_requests (
    request_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    request_type VARCHAR(40) NOT NULL,
    details TEXT,
    status VARCHAR(40) NOT NULL DEFAULT 'pending',
    response_summary TEXT,
    processed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS data_breach_incidents (
    incident_id SERIAL PRIMARY KEY,
    severity VARCHAR(20) NOT NULL DEFAULT 'high',
    summary TEXT NOT NULL,
    affected_scope VARCHAR(255) NOT NULL,
    containment_actions TEXT,
    authority_notified BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(40) NOT NULL DEFAULT 'investigating',
    reported_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);
