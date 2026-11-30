-- V15: align request_hash with the JPA mapping (@Column(length = 64) -> VARCHAR).
-- V12 created the column as CHAR(64); PostgreSQL reports bpchar, which fails
-- Hibernate schema validation because the entity expects VARCHAR.
-- Existing values are fixed-length SHA-256 hex digests, so the conversion
-- preserves data and the declared length.

ALTER TABLE transactions
    ALTER COLUMN request_hash TYPE VARCHAR(64);
