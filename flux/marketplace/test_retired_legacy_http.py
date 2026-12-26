"""HTTP regression: retired delivery paths cannot be activated by inherited flags."""
import io
import json
import os
import sqlite3
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch, Mock

import server


def request(path, method="GET", query="", payload=b"{}"):
    result = {}
    def start(status, headers):
        result["status"] = status
        result["headers"] = dict(headers)
    body = b"".join(server.application({
        "PATH_INFO": path, "REQUEST_METHOD": method, "QUERY_STRING": query,
        "HTTP_ORIGIN": "https://levif-art.fr",
        "CONTENT_LENGTH": str(len(payload)), "wsgi.input": io.BytesIO(payload),
    }, start))
    result["body"] = json.loads(body)
    return result


class RetiredLegacyHTTPTests(unittest.TestCase):
    def test_delivery_paths_refuse_before_db_or_stripe_even_with_checkout_flag(self):
        for flag in ("false", "true"):
            with patch.dict(os.environ, {"FLUX_CHECKOUT_OPEN": flag, "STRIPE_SECRET_KEY": "fixture-only"}), \
                 patch.object(server.sqlite3, "connect") as conn, \
                 patch.object(server, "stripe_session") as stripe, \
                 patch.object(server, "fulfill") as fulfill:
                for path, method in (("/unlock", "POST"), ("/webhook", "POST"),
                                     ("/download", "GET"), ("/account/download", "GET")):
                    with self.subTest(path=path, flag=flag):
                        r = request(path, method)
                        self.assertEqual(r["status"], "503 Service Unavailable")
                        self.assertEqual(r["body"], {"checkout_open": False,
                            "status": "secure_delivery_not_available"})
                        self.assertNotIn("Set-Cookie", r["headers"])
                        self.assertEqual(r["headers"]["Cache-Control"], "no-store")
                conn.assert_not_called()
                stripe.assert_not_called()
                fulfill.assert_not_called()

    def test_paid_fixture_cannot_create_legacy_order_when_sales_closed(self):
        db = sqlite3.connect(":memory:")
        try:
            db.executescript("""
                CREATE TABLE releases(sku TEXT,version TEXT,verified INTEGER);
                INSERT INTO releases VALUES('TEST-1','v1',1);
                CREATE TABLE offers(link_id TEXT,sku TEXT,version TEXT,price_id TEXT,
                    amount INTEGER,currency TEXT,enabled INTEGER);
                INSERT INTO offers VALUES('plink_test','TEST-1','v1','price_test',2900,'eur',0);
                CREATE TABLE orders(session_id TEXT PRIMARY KEY,link_id TEXT,email TEXT,
                    token_hash TEXT,created INTEGER,revoked INTEGER DEFAULT 0);
            """)
            sid = "cs_test_1234567890ABCDEF"
            session = dict(id=sid,payment_status="paid",status="complete",mode="payment",
                payment_link="plink_test",amount_total=2900,currency="eur",
                customer_details={"email":"fixture@example.invalid"},
                line_items={"data":[{"quantity":1,"price":{"id":"price_test"}}]})
            with patch.dict(os.environ, {"FLUX_MARKET_DB": ":memory:",
                     "FLUX_CHECKOUT_OPEN": "false", "FLUX_ORDER_SECRET":"fixture-only"}), \
                 patch.object(server.sqlite3, "connect", return_value=db) as conn, \
                 patch.object(server, "closing", side_effect=lambda conn: nullcontext(conn)), \
                 patch.object(server, "stripe_session", return_value=session) as stripe:
                r = request("/unlock", "POST", payload=json.dumps({"session_id":sid}).encode())
                self.assertEqual(r["status"], "503 Service Unavailable")
                self.assertNotIn("Set-Cookie", r["headers"])
                conn.assert_not_called()
                stripe.assert_not_called()
                self.assertEqual(db.execute("SELECT count(*) FROM orders").fetchone()[0], 0)
        finally:
            db.close()

    def test_catalogue_and_product_preserved_no_legacy_checkout_url(self):
        db = sqlite3.connect(":memory:")
        try:
            db.executescript("""
                CREATE TABLE products(sku TEXT PRIMARY KEY,title TEXT,description TEXT,
                    family TEXT,occupation TEXT,tier TEXT,price_cents INTEGER,
                    currency TEXT,published INTEGER);
                INSERT INTO products VALUES('TEST-1','Fixture','Description',
                    'Python','Atelier','Essentiel',2900,'eur',1);
                INSERT INTO products VALUES('TEST-2','Private','Description',
                    'Python','Atelier','Essentiel',3900,'eur',0);
                CREATE TABLE releases(sku TEXT,version TEXT,verified INTEGER);
                INSERT INTO releases VALUES('TEST-1','v1',1);
                CREATE TABLE offers(sku TEXT,version TEXT,url TEXT,enabled INTEGER,
                    amount INTEGER,currency TEXT);
                INSERT INTO offers VALUES('TEST-1','v1','https://buy.stripe.com/test_fixture',
                    1,2900,'eur');
            """)
            with patch.dict(os.environ, {"FLUX_MARKET_DB": ":memory:", "FLUX_CHECKOUT_OPEN": "true"}), \
                 patch.object(server.sqlite3, "connect", return_value=db), \
                 patch.object(server, "closing", side_effect=lambda conn: nullcontext(conn)):
                product = request("/product", query="sku=TEST-1")
                self.assertEqual(product["status"], "200 OK")
                self.assertEqual(product["body"]["product"]["price_cents"], 2900)
                self.assertEqual(product["body"]["product"]["title"], "Fixture")
                self.assertIsNone(product["body"]["checkout"])
                self.assertEqual(request("/product", query="sku=TEST-2")["status"], "404 Not Found")
                catalogue = request("/catalogue", query="family=Python")
                self.assertEqual(catalogue["status"], "200 OK")
                self.assertEqual([x["sku"] for x in catalogue["body"]["items"]], ["TEST-1"])
                self.assertEqual(request("/unrelated")["status"], "404 Not Found")
                self.assertEqual(db.execute("SELECT enabled FROM offers").fetchone()[0], 1)
        finally:
            db.close()

    def test_non_delivery_account_route_still_delegates(self):
        db = sqlite3.connect(":memory:")
        stub = Mock(side_effect=lambda db, env, reply: reply("200 OK", {"items":[]}))
        try:
            with patch.dict(os.environ, {"FLUX_MARKET_DB": ":memory:"}), \
                 patch.dict("sys.modules", {"customer_api": SimpleNamespace(handle=stub)}), \
                 patch.object(server.sqlite3, "connect", return_value=db), \
                 patch.object(server, "closing", side_effect=lambda conn: nullcontext(conn)):
                self.assertEqual(request("/account/library")["status"], "200 OK")
                stub.assert_called_once()
        finally:
            db.close()
