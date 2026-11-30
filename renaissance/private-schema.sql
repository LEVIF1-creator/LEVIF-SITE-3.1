PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS projects (
 id TEXT PRIMARY KEY NOT NULL,
 branch TEXT NOT NULL CHECK(branch IN ('CariCkat','FLUX','YOSSI','BEB')),
 status TEXT NOT NULL CHECK(status IN ('draft','quoted','accepted','in_progress','review','delivered','closed','declined','cancelled')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS lead_keys (
 source TEXT NOT NULL CHECK(length(trim(source))>0),
 external_id TEXT NOT NULL CHECK(length(trim(external_id))>0),
 project_id TEXT REFERENCES projects(id),
 PRIMARY KEY(source,external_id)
);
CREATE TABLE IF NOT EXISTS financial_events (
 project_id TEXT NOT NULL REFERENCES projects(id),
 event_id TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('payment','credit','refund')),
 amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents>0),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(project_id,event_id)
);
CREATE TRIGGER IF NOT EXISTS financial_no_update BEFORE UPDATE ON financial_events BEGIN SELECT RAISE(ABORT,'Append-only ledger'); END;
CREATE TRIGGER IF NOT EXISTS financial_no_delete BEFORE DELETE ON financial_events BEGIN SELECT RAISE(ABORT,'Append-only ledger'); END;
