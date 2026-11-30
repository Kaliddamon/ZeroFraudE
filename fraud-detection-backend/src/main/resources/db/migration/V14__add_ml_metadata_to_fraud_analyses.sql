-- V14: ML metadata on fraud_analyses (A1)
-- Additive only. V1-V13 are immutable.

ALTER TABLE fraud_analyses ADD COLUMN IF NOT EXISTS anomaly_alert BOOLEAN;
ALTER TABLE fraud_analyses ADD COLUMN IF NOT EXISTS is_cold_start BOOLEAN;
ALTER TABLE fraud_analyses ADD COLUMN IF NOT EXISTS model_contract_version VARCHAR(16);
ALTER TABLE fraud_analyses ADD COLUMN IF NOT EXISTS explanation_source VARCHAR(16);