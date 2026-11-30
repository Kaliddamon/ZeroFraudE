-- V12: Idempotency, analysis status, lease and retry (A1)
-- Additive only. V1-V11 are immutable.

ALTER TABLE transactions ADD COLUMN IF NOT EXISTS created_by_user_id UUID REFERENCES users(id);
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(64);
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS request_hash CHAR(64);
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS analysis_status VARCHAR(24) NOT NULL DEFAULT 'NOT_ANALYZED_UNKNOWN';
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS analysis_attempted_at TIMESTAMPTZ;
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS processing_lease_expires_at TIMESTAMPTZ;
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS analysis_error TEXT;
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS analysis_retry_count INT NOT NULL DEFAULT 0;

CREATE UNIQUE INDEX IF NOT EXISTS uq_transactions_idempotency
    ON transactions (created_by_user_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_transactions_analysis_status ON transactions (analysis_status);
CREATE INDEX IF NOT EXISTS idx_transactions_lease ON transactions (processing_lease_expires_at)
    WHERE analysis_status IN ('PENDING', 'PROCESSING');