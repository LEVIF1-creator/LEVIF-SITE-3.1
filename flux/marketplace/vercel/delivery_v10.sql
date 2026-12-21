-- Additive, isolated migration. No live payment or offer activation.
BEGIN;
CREATE TABLE IF NOT EXISTS flux_market.test_order_receipts (
 session_id text PRIMARY KEY REFERENCES flux_market.orders(session_id),
 payment_intent text NOT NULL UNIQUE,
 link_id text NOT NULL REFERENCES flux_market.offers(link_id),
 sku text NOT NULL, version text NOT NULL,
 amount integer NOT NULL CHECK(amount>0), currency text NOT NULL,
 sha256 text NOT NULL CHECK(sha256 ~ '^[a-f0-9]{64}$'),
 FOREIGN KEY(sku,version) REFERENCES flux_market.releases(sku,version)
);
REVOKE ALL ON flux_market.test_order_receipts FROM PUBLIC;
COMMIT;
