import unittest,tempfile,zipfile,sqlite3
from pathlib import Path
from contextlib import closing
import titan_objects as obj

class ObjectTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/"a.zip"; b=root/"b.zip"
            with zipfile.ZipFile(a,"w") as z:
                z.writestr("a.txt",b"same");z.writestr("b.txt",b"same")
            m=obj.store(a,root)
            self.assertEqual(len(list((root/"objects").iterdir())),1)
            obj.restore(m,root,b)
            with zipfile.ZipFile(b) as z:self.assertEqual(z.read("b.txt"),b"same")
            with self.assertRaises(FileExistsError):obj.restore(m,root,b)
            self.assertTrue(a.exists())
    def test_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a.zip"
            with zipfile.ZipFile(a,"w") as z:z.writestr("a",b"good")
            m=obj.store(a,root)
            (root/"objects"/m["members"][0]["sha256"]).write_bytes(b"bad")
            with self.assertRaises(ValueError):obj.restore(m,root,root/"b.zip")
            self.assertFalse((root/"b.zip").exists())
    def test_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a.zip"
            with zipfile.ZipFile(a,"w") as z:z.writestr("../bad",b"x")
            with self.assertRaises(ValueError):obj.store(a,root)
    def test_ingestion_idempotent(self):
        with tempfile.TemporaryDirectory() as d, closing(sqlite3.connect(":memory:")) as db:
            root=Path(d);a=root/"a.zip"
            with zipfile.ZipFile(a,"w") as z:z.writestr("a",b"good")
            self.assertEqual(obj.ingest(db,[a],root)["stored"],1)
            self.assertEqual(obj.ingest(db,[a],root)["existing"],1)
