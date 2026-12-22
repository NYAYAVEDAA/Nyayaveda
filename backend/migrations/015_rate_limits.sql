-- Additive PostgreSQL rate-limiting bucket table (replaces Redis with zero external deps).
-- Safe to apply multiple times; does not modify or drop any existing tables or data.
CREATE TABLE IF NOT EXISTS rate_limit_buckets (
    bucket_key VARCHAR(255) PRIMARY KEY,
    window_start DOUBLE PRECISION NOT NULL,
    count INTEGER NOT NULL,
    expires_at DOUBLE PRECISION NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_rate_limit_buckets_expires_at
    ON rate_limit_buckets (expires_at);
