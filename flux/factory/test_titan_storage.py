import sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import titan_storage as storage


class StoragePresenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def archive(self,name,body="abc"):
        path=self.root/name
        with zipfile.ZipFile(path,"w") as z:z.writestr("a.txt",body)
        return path

    def test_absence_preserves_historic_members(self):
        p=self.archive("one.zip")
        self.assertEqual(storage.inventory(self.db,self.root)["presence_last_observed"],{"present":1})
        p.unlink()
        r=storage.inventory(self.db,self.root)
        self.assertEqual(r["scanned_archives"],1)
        self.assertEqual(r["logical_member_bytes"],3)
        self.assertEqual(r["presence_last_observed"],{"absent":1})
        self.assertTrue(r["presence_complete_this_cycle"])
        self.assertEqual(r["deleted_bytes"],0)

    def test_race_disappearance_does_not_raise(self):
        p=self.archive("one.zip")
        storage.inventory(self.db,self.root)
        p.unlink()
        with patch.object(Path,"rglob",return_value=[p]):
            r=storage.inventory(self.db,self.root)
        self.assertEqual(r["scan_unavailable"],1)
        self.assertEqual(r["presence_last_observed"],{"absent":1})

    def test_rotating_bounded_window(self):
        a,b,c=(self.archive(n+".zip") for n in "abc")
        self.assertEqual(storage.inventory(self.db,self.root)["scanned_archives"],3)
        for p in (a,b,c):p.unlink()
        for _ in range(3):
            r=storage.inventory(self.db,self.root,limit=1)
            self.assertEqual(r["presence_checked_this_cycle"],1)
            self.assertFalse(r["presence_complete_this_cycle"])
        self.assertEqual(r["presence_last_observed"],{"absent":3})

    def test_unreadable_is_not_false_absence(self):
        p=self.archive("one.zip");storage.inventory(self.db,self.root)
        original=Path.stat
        def stat(path,*args,**kwargs):
            if path==p:raise PermissionError("fixture")
            return original(path,*args,**kwargs)
        with patch.object(Path,"stat",stat):
            r=storage.inventory(self.db,self.root)
        self.assertEqual(r["presence_last_observed"],{"unknown":1})

if __name__=="__main__":unittest.main()
