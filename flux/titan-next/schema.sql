BEGIN;
CREATE SCHEMA IF NOT EXISTS flux_titan;
CREATE TABLE IF NOT EXISTS flux_titan.domain (
 id text PRIMARY KEY, name text NOT NULL, source text NOT NULL, source_code text NOT NULL,
 kind text NOT NULL CHECK(kind IN ('occupation','web_domain','specialization','use_case')),
 UNIQUE(source,source_code)
);
CREATE TABLE IF NOT EXISTS flux_titan.product (
 id text PRIMARY KEY, domain_id text NOT NULL REFERENCES flux_titan.domain(id),
 lane text NOT NULL CHECK(lane IN ('python','make','web')),
 variant text NOT NULL, title text NOT NULL, description text NOT NULL,
 status text NOT NULL DEFAULT 'planned' CHECK(status IN ('planned','development','available')),
 qualified_at timestamptz, private_archive_key text, sha256 text,
 search_vector tsvector GENERATED ALWAYS AS (to_tsvector('french'::regconfig,title || ' ' || description)) STORED,
 UNIQUE(domain_id,lane,variant),
 CHECK(status <> 'available' OR (qualified_at IS NOT NULL AND private_archive_key IS NOT NULL AND sha256 ~ '^[0-9a-f]{64}$'))
);
CREATE INDEX IF NOT EXISTS titan_search ON flux_titan.product USING gin(search_vector);
CREATE INDEX IF NOT EXISTS titan_filter ON flux_titan.product(lane,status,id);
CREATE INDEX IF NOT EXISTS titan_domain ON flux_titan.product(domain_id,id);
ALTER TABLE flux_titan.domain ENABLE ROW LEVEL SECURITY;
ALTER TABLE flux_titan.product ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON SCHEMA flux_titan FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA flux_titan FROM PUBLIC;
COMMIT;
