-- Additive, test-only. Run after schema.sql, delivery_v10.sql and accounts_v11.sql.
BEGIN;
CREATE TABLE IF NOT EXISTS flux_market.test_download_consents (
 session_id text NOT NULL REFERENCES flux_market.test_order_receipts(session_id) CHECK(session_id ~ '^cs_test_[A-Za-z0-9]{1,200}$'),
 customer_id text NOT NULL REFERENCES flux_market.test_customers(id),
 policy_version text NOT NULL CHECK(policy_version ~ '^[A-Za-z0-9_.-]{1,64}$'),
 policy_sha256 text NOT NULL CHECK(policy_sha256 ~ '^[a-f0-9]{64}$'),
 acceptance_ref text NOT NULL UNIQUE CHECK(length(acceptance_ref) BETWEEN 1 AND 128),
 acceptance_sha256 text NOT NULL CHECK(acceptance_sha256 ~ '^[a-f0-9]{64}$'),
 accepted_at bigint NOT NULL CHECK(accepted_at>0),
 immediate_performance_at bigint NOT NULL CHECK(immediate_performance_at=accepted_at),
 loss_acknowledged_at bigint NOT NULL CHECK(loss_acknowledged_at=accepted_at),
 confirmation_ref text NOT NULL UNIQUE CHECK(length(confirmation_ref) BETWEEN 1 AND 128),
 confirmation_sha256 text NOT NULL CHECK(confirmation_sha256 ~ '^[a-f0-9]{64}$'),
 confirmed_at bigint NOT NULL CHECK(confirmed_at>=accepted_at),
 expires_at bigint NOT NULL CHECK(expires_at>confirmed_at),
 revoked_at bigint CHECK(revoked_at>=accepted_at),
 PRIMARY KEY(session_id,policy_version)
);
CREATE INDEX IF NOT EXISTS test_download_consents_expiry ON flux_market.test_download_consents(expires_at);
REVOKE ALL ON flux_market.test_download_consents FROM PUBLIC;
COMMIT;

