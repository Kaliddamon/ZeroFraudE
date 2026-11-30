-- V11: auth_version for JWT invalidation (A0.2)
-- Additive only. V1-V10 are immutable.

ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_version BIGINT NOT NULL DEFAULT 0;

-- Invalidate sessions for users whose security state requires re-authentication
UPDATE users SET auth_version = 1
WHERE must_change_password = TRUE
   OR bootstrap_default = TRUE
   OR active = FALSE;