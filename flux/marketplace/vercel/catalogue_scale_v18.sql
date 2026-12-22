-- Additive read-only catalogue indexes. Does not publish a single product.
-- Apply only to the same validated database as schema.sql. For an existing
-- large production table, plan a maintenance window or an authorized
-- CONCURRENTLY migration; this file is designed for fresh/test databases.
BEGIN;
CREATE INDEX IF NOT EXISTS flux_published_sku_c ON flux_market.products (sku COLLATE "C") WHERE published=true;
CREATE INDEX IF NOT EXISTS flux_published_family_sku_c ON flux_market.products (family,sku COLLATE "C") WHERE published=true;
CREATE INDEX IF NOT EXISTS flux_published_occupation_sku_c ON flux_market.products (occupation,sku COLLATE "C") WHERE published=true;
CREATE INDEX IF NOT EXISTS flux_published_tier_sku_c ON flux_market.products (tier,sku COLLATE "C") WHERE published=true;
COMMIT;
