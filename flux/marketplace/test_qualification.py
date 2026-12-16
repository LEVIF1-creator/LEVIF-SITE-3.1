import hashlib
import pathlib
import sqlite3
import tempfile
import unittest
import zipfile
from qualify_release import qualify

class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name)
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(pathlib.Path(__file__).with_name("schema.sql").read_text(encoding="utf8"))
        self.db.execute("INSERT INTO products(sku,title,description,family,occupation,tier,price_cents) VALUES(?,?,?,?,?,?,?)",("TEST","Synthetic","Fixture","Python","Test","Simple",2900))
        self.db.commit()
    def archive(self,name="test.zip",member="README.txt"):
        p=self.root/name
        with zipfile.ZipFile(p,"w") as z:z.writestr(member,"Synthetic fixture")
        return dict(sku="TEST",version="1",object_key=name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),runtime_test=True,business_review=True,privacy_review=True,license_review=True,documentation_review=True)
    def test_release(self):
        e=self.archive()
        self.assertTrue(qualify(self.db,self.root,e)["verified"])
        self.assertFalse(qualify(self.db,self.root,e)["payment_enabled_by_this_operation"])
        self.assertEqual(self.db.execute("SELECT published FROM products").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM offers").fetchone()[0],0)
    def test_missing_review(self):
        e=self.archive();e["privacy_review"]=False
        with self.assertRaises(ValueError):qualify(self.db,self.root,e)
    def test_digest(self):
        e=self.archive();e["sha256"]="0"*64
        with self.assertRaises(ValueError):qualify(self.db,self.root,e)
    def test_traversal(self):
        e=self.archive(member="../outside.txt")
        with self.assertRaises(ValueError):qualify(self.db,self.root,e)
    def test_immutable(self):
        qualify(self.db,self.root,self.archive())
        with self.assertRaises(ValueError):qualify(self.db,self.root,self.archive("other.zip"))
    def test_unknown_sku(self):
        e=self.archive();e["sku"]="UNKNOWN"
        with self.assertRaises(ValueError):qualify(self.db,self.root,e)

if __name__=="__main__":unittest.main()
