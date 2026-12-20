-- Test-only account/session migration; no public endpoint or mail service.
BEGIN;
CREATE TABLE IF NOT EXISTS flux_market.test_customers (
 id text PRIMARY KEY, email text NOT NULL UNIQUE, verified_at bigint NOT NULL
);
CREATE TABLE IF NOT EXISTS flux_market.test_login_limits (
 email text PRIMARY KEY, window_start bigint NOT NULL, attempts integer NOT NULL CHECK(attempts>0)
);
CREATE TABLE IF NOT EXISTS flux_market.test_login_challenges (
 token_hash text PRIMARY KEY CHECK(token_hash ~ '^[a-f0-9]{64}$'),
 email text NOT NULL, expires bigint NOT NULL
);
CREATE INDEX IF NOT EXISTS test_login_challenges_expiry ON flux_market.test_login_challenges(expires);
CREATE TABLE IF NOT EXISTS flux_market.test_customer_sessions (
 token_hash text PRIMARY KEY CHECK(token_hash ~ '^[a-f0-9]{64}$'),
 customer_id text NOT NULL REFERENCES flux_market.test_customers(id), expires bigint NOT NULL
);
CREATE INDEX IF NOT EXISTS test_customer_sessions_expiry ON flux_market.test_customer_sessions(expires);
REVOKE ALL ON flux_market.test_customers, flux_market.test_login_limits,
 flux_market.test_login_challenges, flux_market.test_customer_sessions FROM PUBLIC;
COMMIT;
