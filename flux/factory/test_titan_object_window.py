"""Bounded local object-storage maintenance; disposable synthetic ZIPs only."""
import os,sqlite3,tempfile,unittest,zipfile,json
from pathlib import Path
from unittest.mock import patch
import titan_objects as objects
import titan_storage as inventory


class ObjectWindowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.output=self.root/"output";self.output.mkdir()
        self.store=self.root/"objects"
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.privacy=[]
    def archive(self,name,body):
        path=self.output/name
        with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_STORED) as z:
            info=zipfile.ZipInfo("file.txt",(2020,1,1,0,0,0))
            z.writestr(info,body)
        return path
    def gate(self,z):
        self.privacy.append(Path(z.filename).name)
    def scan(self):inventory.inventory(self.db,self.output)
    def window(self,limit=20,guard=lambda:True,gate=None):
        return objects.ingest_window(self.db,self.output,self.store,gate or self.gate,limit=limit,should_continue=guard)
    def test_existing_stock_is_bounded_and_new_path_prioritized(self):
        paths=[self.archive(f"{i:03}.zip",str(i)) for i in range(80)]
        self.scan()
        self.assertEqual(objects.ingest(self.db,paths,self.store,limit=100)["stored"],80)
        touched=set()
        for _ in range(8):
            self.privacy.clear()
            with patch.object(objects,"archive_digest",wraps=objects.archive_digest) as hashed:
                result=self.window()
            self.assertEqual(result["attempted"],20)
            self.assertEqual(result["existing"],20)
            self.assertEqual(hashed.call_count,20)
            self.assertEqual(len(self.privacy),20)
            touched.update(self.privacy)
        self.assertEqual(touched,{p.name for p in paths})
        new=self.archive("000-NEW.zip","new")
        self.scan();self.privacy.clear()
        result=self.window()
        self.assertIn(new.name,self.privacy)
        self.assertEqual(result["stored"],1)
        self.assertEqual(result["attempted"],20)
        self.assertTrue(all(p.exists() for p in paths+[new]))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM object_archives").fetchone()[0],81)

    def test_rejections_count_and_gate_stops_before_next_zip(self):
        for i in range(10):self.archive(f"{i:02}.zip",str(i))
        self.scan()
        def reject(z):
            self.gate(z)
            raise ValueError("synthetic refused archive")
        with patch.object(objects,"archive_digest") as hashed:
            result=self.window(limit=5,guard=iter([True,True,True,False]).__next__,gate=reject)
        self.assertEqual(result["attempted"],3)
        self.assertEqual(result["privacy_rejected"],3)
        self.assertEqual(result["stop_reason"],"resource_or_operator_gate")
        self.assertEqual(len(self.privacy),3)
        self.assertEqual(hashed.call_count,0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM object_path_observations").fetchone()[0],3)
        self.privacy.clear()
        result=self.window(limit=5)
        self.assertEqual(result["attempted"],5)
        self.assertEqual(len(self.privacy),5)

    def test_rotation_detects_rewrite_even_if_size_and_mtime_unchanged(self):
        a=self.archive("a.zip","AAAA")
        self.archive("b.zip","other")
        self.scan()
        self.window(limit=2)
        old=a.stat()
        old_digest=objects.archive_digest(a)
        self.archive("a.zip","BBBB")
        os.utime(a,ns=(old.st_atime_ns,old.st_mtime_ns))
        self.assertEqual((a.stat().st_size,a.stat().st_mtime_ns),(old.st_size,old.st_mtime_ns))
        self.scan()
        new_digest=objects.archive_digest(a)
        self.assertNotEqual(old_digest,new_digest)
        for _ in range(2):self.window(limit=1)
        self.assertTrue(self.db.execute("SELECT 1 FROM object_archives WHERE digest=?",(new_digest,)).fetchone())
        self.assertTrue(self.db.execute("SELECT 1 FROM object_archives WHERE digest=?",(old_digest,)).fetchone())

    def test_factory_integration_stops_when_pressure_changes(self):
        import factory,factory_control
        for i in range(5):self.archive(f"{i}.zip",str(i))
        with patch.object(factory,"STATE",self.root),patch.object(factory,"titan_selftest",return_value=True),patch.object(factory,"privacy_gate",side_effect=self.gate),patch.object(factory_control,"stage_pressure",side_effect=[None,"windows_cpu_saturated"]):
            factory.titan_storage_audit()
        report=json.loads((self.root/"titan-storage.json").read_text())
        self.assertEqual(report["object_storage"]["attempted"],1)
        self.assertEqual(report["object_storage"]["stored"],1)
        self.assertEqual(report["object_storage"]["stop_reason"],"resource_or_operator_gate")
        self.assertEqual(len(self.privacy),1)
        self.assertEqual(len(list(self.output.glob("*.zip"))),5)

    def test_archive_hash_streamed_and_mutation_never_stored_under_old_digest(self):
        p=self.archive("one.zip","first")
        self.scan()
        before=objects.archive_digest(p)
        original_read=Path.read_bytes
        def read_bytes(path):
            if path==p:raise AssertionError("whole ZIP read")
            return original_read(path)
        original_store=objects.store
        def mutate(archive,root):
            manifest=original_store(archive,root)
            self.archive("one.zip","changed")
            return manifest
        with patch.object(Path,"read_bytes",read_bytes),patch.object(objects,"store",side_effect=mutate):
            result=self.window()
        self.assertEqual(result["failed"],1)
        self.assertFalse(self.db.execute("SELECT 1 FROM object_archives WHERE digest=?",(before,)).fetchone())
        self.assertTrue(p.exists())
        self.scan();self.assertEqual(self.window()["stored"],1)
        self.assertTrue(self.db.execute("SELECT 1 FROM object_archives WHERE digest=?",(objects.archive_digest(p),)).fetchone())

if __name__=="__main__":unittest.main()
