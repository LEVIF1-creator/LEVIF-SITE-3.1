-- PostgreSQL counterpart of the existing local marketplace; no provisioning or activation.
BEGIN;
CREATE SCHEMA IF NOT EXISTS flux_market;
CREATE TABLE IF NOT EXISTS flux_market.products (
 sku text PRIMARY KEY CHECK (sku ~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$'),
 title text NOT NULL, description text NOT NULL,
 family text NOT NULL CHECK (family IN ('Python','Make','Web','Application')),
 occupation text NOT NULL, tier text NOT NULL,
 price_cents integer NOT NULL CHECK (price_cents>0),
 currency text NOT NULL DEFAULT 'eur' CHECK (currency ~ '^[a-z]{3}$'),
 published boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS flux_market.releases (
 sku text NOT NULL REFERENCES flux_market.products(sku), version text NOT NULL,
 object_key text NOT NULL UNIQUE, sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
 verified boolean NOT NULL DEFAULT false, PRIMARY KEY(sku,version)
);
CREATE TABLE IF NOT EXISTS flux_market.offers (
 link_id text PRIMARY KEY, sku text NOT NULL, version text NOT NULL, price_id text NOT NULL,
 amount integer NOT NULL CHECK(amount>0), currency text NOT NULL CHECK(currency ~ '^[a-z]{3}$'),
 url text NOT NULL, enabled boolean NOT NULL DEFAULT false,
 FOREIGN KEY(sku,version) REFERENCES flux_market.releases(sku,version)
);
CREATE TABLE IF NOT EXISTS flux_market.orders (
 session_id text PRIMARY KEY, link_id text NOT NULL REFERENCES flux_market.offers(link_id),
 email text NOT NULL, token_hash text NOT NULL UNIQUE, created bigint NOT NULL,
 revoked boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS flux_product_filters ON flux_market.products(published,family,occupation,tier,sku);
CREATE INDEX IF NOT EXISTS flux_offer_sku ON flux_market.offers(sku,enabled);
CREATE INDEX IF NOT EXISTS flux_product_search ON flux_market.products USING gin (
 to_tsvector('simple'::regconfig,title || ' ' || description || ' ' || occupation)
);
REVOKE ALL ON SCHEMA flux_market FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA flux_market FROM PUBLIC;
COMMIT;
