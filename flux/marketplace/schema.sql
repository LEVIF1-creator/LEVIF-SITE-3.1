PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS products(sku TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,family TEXT NOT NULL CHECK(family IN ('Python','Make','Web','Application')),occupation TEXT NOT NULL,tier TEXT NOT NULL,price_cents INTEGER NOT NULL CHECK(price_cents>0),currency TEXT NOT NULL DEFAULT 'eur',published INTEGER NOT NULL DEFAULT 0 CHECK(published IN (0,1)));
CREATE TABLE IF NOT EXISTS releases(sku TEXT REFERENCES products(sku),version TEXT NOT NULL,object_key TEXT NOT NULL UNIQUE,sha256 TEXT NOT NULL,verified INTEGER NOT NULL DEFAULT 0 CHECK(verified IN (0,1)),PRIMARY KEY(sku,version));
CREATE TABLE IF NOT EXISTS offers(link_id TEXT PRIMARY KEY,sku TEXT NOT NULL,version TEXT NOT NULL,price_id TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),currency TEXT NOT NULL,url TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),FOREIGN KEY(sku,version) REFERENCES releases(sku,version));
CREATE TABLE IF NOT EXISTS orders(session_id TEXT PRIMARY KEY,link_id TEXT NOT NULL REFERENCES offers(link_id),email TEXT NOT NULL,token_hash TEXT NOT NULL UNIQUE,created INTEGER NOT NULL,revoked INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS product_filters ON products(published,family,occupation,tier,sku);
CREATE INDEX IF NOT EXISTS offer_sku ON offers(sku,enabled);
CREATE VIRTUAL TABLE IF NOT EXISTS product_search USING fts5(sku UNINDEXED,title,description,occupation);
