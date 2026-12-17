import json,sqlite3,tempfile,unittest
from pathlib import Path
from titan_discovery import discover,classify

class DiscoveryTests(unittest.TestCase):
    def test_incremental_discovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"flux/metiers/systems.json"
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps({"A":[{"title":"Doublons","benefit":"Détecter les doublons"},{"title":"Échéance","benefit":"Contrôler le retard"}]}),encoding="utf8")
            db=sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            self.assertEqual(discover(db,root,1)["processed"],1)
            self.assertEqual(discover(db,root,1)["processed"],2)
            self.assertEqual(discover(db,root,1)["new_candidates"],0)
            self.assertEqual(classify(db),{"deduplication":1,"deadline":1})
            self.assertEqual(classify(db),{})
            self.assertEqual(db.execute("SELECT count(*) FROM discovery_triage WHERE state='schema_required'").fetchone()[0],2)
