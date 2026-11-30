-- V10: Provenance classification + admin credential state (A0.1)
--
-- Moves the data_provenance column from A1 into A0 so that a partial A0
-- deployment never exposes seeded/demo rows as operational transactions.
-- V1-V9 are immutable; this migration is additive only.

-- 1. Provenance column on transactions
ALTER TABLE transactions ADD COLUMN IF NOT EXISTS data_provenance VARCHAR(16) NOT NULL DEFAULT 'UNKNOWN';

ALTER TABLE transactions ADD CONSTRAINT chk_transactions_data_provenance
    CHECK (data_provenance IN ('UNKNOWN', 'SYNTHETIC', 'DEMO', 'IMPORTED', 'LIVE'));

CREATE INDEX IF NOT EXISTS idx_transactions_data_provenance ON transactions (data_provenance);

-- Mark the two V7 seed transactions as DEMO (fixed UUIDs from V7__insert_mock_data.sql)
UPDATE transactions
SET data_provenance = 'DEMO'
WHERE id IN (
    'b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22',
    'b2eebc99-9c0b-4ef8-bb6d-6bb9bd380a33'
);

-- 2. Admin credential state on users
ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_updated_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS bootstrap_default BOOLEAN NOT NULL DEFAULT FALSE;

-- Mark the V6 seeded admin as bootstrap_default and force rotation,
-- but only if its password hash is still the documented default.
UPDATE users
SET bootstrap_default = TRUE,
    must_change_password = TRUE
WHERE id = 'a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11'
  AND password_hash = '$2b$12$H/hFnDw7/Y9WZpitUuVqRu8pfX05yU/7NI8UI8Ew60Jgy805xb7mi';