import sqlite3, unittest
from pathlib import Path
import accounts, customer_api

class PurchaseLibraryTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        self.db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf8"))
        accounts.init(self.db)
        self.uid=accounts.register(self.db,"buyer@example.com","test-password-123")
        self.db.execute("UPDATE customers SET verified=1 WHERE id=?",(self.uid,))
        self.token=accounts.login(self.db,"buyer@example.com","test-password-123")
        self.db.execute("INSERT INTO products VALUES(?,?,?,?,?,?,?,?,?)",("SKU","Test","Test","Python","Test","Expert",2900,"eur",0))
        for v in ("1","2"):
            self.db.execute("INSERT INTO releases VALUES(?,?,?,?,?)",("SKU",v,v+".zip","0"*64,1))
        self.db.execute("INSERT INTO offers VALUES(?,?,?,?,?,?,?,?)",("link","SKU","1","price",2900,"eur","https://example.com",0))
        self.db.execute("INSERT INTO orders VALUES(?,?,?,?,?,?)",("session","link","buyer@example.com","hash",0,0))
        self.db.commit()
    def library(self,token):
        return customer_api.handle(self.db,{"PATH_INFO":"/account/library","REQUEST_METHOD":"GET","HTTP_COOKIE":"flux_session="+token},lambda status,body,*args:(status,body))
    def test_exact_version(self):
        status,body=self.library(self.token)
        self.assertEqual(status,"200 OK")
        self.assertEqual([x["version"] for x in body["items"]],["1"])
    def test_revoked_order(self):
        self.db.execute("UPDATE orders SET revoked=1")
        self.assertEqual(self.library(self.token)[1]["items"],[])
    def test_anonymous(self):
        self.assertEqual(self.library("invalid")[0],"401 Unauthorized")
    def test_unverified_release(self):
        self.db.execute("UPDATE releases SET verified=0 WHERE version='1'")
        self.assertEqual(self.library(self.token)[1]["items"],[])
