-- Draft PostgreSQL migration; apply only to a private server database.
BEGIN;
CREATE TABLE commerce_purchases (
 session_id text PRIMARY KEY,
 owner_id text NOT NULL,
 sku text NOT NULL,
 payload jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX commerce_purchases_owner_sku ON commerce_purchases(owner_id,sku);
CREATE TABLE commerce_events (
 event_id text PRIMARY KEY,
 session_id text NOT NULL REFERENCES commerce_purchases(session_id),
 received_at timestamptz NOT NULL DEFAULT now()
);
CREATE FUNCTION commerce_record_purchase(p_event text,p_session text,p_owner text,p_sku text,p_payload jsonb)
RETURNS void LANGUAGE plpgsql SECURITY INVOKER AS $$
BEGIN
 IF p_event IS NULL OR p_session IS NULL OR p_owner IS NULL OR p_sku IS NULL OR p_payload IS NULL THEN RAISE EXCEPTION 'Missing purchase data'; END IF;
 INSERT INTO commerce_purchases(session_id,owner_id,sku,payload)
 VALUES(p_session,p_owner,p_sku,p_payload) ON CONFLICT(session_id) DO NOTHING;
 IF NOT EXISTS(SELECT 1 FROM commerce_purchases WHERE session_id=p_session AND owner_id=p_owner AND sku=p_sku) THEN RAISE EXCEPTION 'Purchase identity mismatch'; END IF;
 INSERT INTO commerce_events(event_id,session_id) VALUES(p_event,p_session) ON CONFLICT(event_id) DO NOTHING;
 IF NOT EXISTS(SELECT 1 FROM commerce_events WHERE event_id=p_event AND session_id=p_session) THEN RAISE EXCEPTION 'Event identity mismatch'; END IF;
END;
$$;
REVOKE ALL ON commerce_purchases,commerce_events FROM PUBLIC;
REVOKE ALL ON FUNCTION commerce_record_purchase(text,text,text,text,jsonb) FROM PUBLIC;
COMMIT;
