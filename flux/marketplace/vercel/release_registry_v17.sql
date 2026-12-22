-- Additive, test-only encrypted Release routing registry. No publication or offers.
BEGIN;
CREATE TABLE IF NOT EXISTS flux_market.test_release_assets (
 sku text NOT NULL, version text NOT NULL,
 sha256 text NOT NULL CHECK(sha256 ~ '^[a-f0-9]{64}$'),
 repository text NOT NULL CHECK(repository ~ '^[a-z0-9][a-z0-9-]{0,38}/[a-z0-9_.-]{1,100}$'),
 release_id bigint NOT NULL CHECK(release_id>0),
 asset_id bigint NOT NULL CHECK(asset_id>0),
 asset_name text NOT NULL CHECK(asset_name ~ '^[a-f0-9]{64}\.fluxenc$'),
 encrypted_sha256 text NOT NULL CHECK(encrypted_sha256 ~ '^[a-f0-9]{64}$'),
 plaintext_bytes integer NOT NULL CHECK(plaintext_bytes BETWEEN 4 AND 67108864),
 proof_ref text NOT NULL CHECK(proof_ref ~ '^[A-Za-z0-9_.:-]{1,128}$'),
 verified_at bigint NOT NULL CHECK(verified_at>0),
 PRIMARY KEY(sku,version),
 UNIQUE(repository,asset_id),
 UNIQUE(repository,release_id,asset_name),
 FOREIGN KEY(sku,version) REFERENCES flux_market.releases(sku,version)
);
-- Keep original association immutable; withdrawal uses releases.verified.
CREATE OR REPLACE FUNCTION flux_market.reject_test_release_asset_change() RETURNS trigger
LANGUAGE plpgsql AS $flux_guard$
BEGIN
 RAISE EXCEPTION 'test release association is immutable';
END;
$flux_guard$;
DO $flux_trigger$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid='flux_market.test_release_assets'::regclass
    AND tgname='test_release_assets_immutable' AND NOT tgisinternal) THEN
  CREATE TRIGGER test_release_assets_immutable BEFORE UPDATE OR DELETE
    ON flux_market.test_release_assets FOR EACH ROW EXECUTE FUNCTION flux_market.reject_test_release_asset_change();
 END IF;
END;
$flux_trigger$;
REVOKE ALL ON flux_market.test_release_assets FROM PUBLIC;
REVOKE ALL ON FUNCTION flux_market.reject_test_release_asset_change() FROM PUBLIC;
COMMIT;

