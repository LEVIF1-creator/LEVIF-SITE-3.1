"""Offline contract tests; no production database or paid services."""
import json
import pathlib
import tempfile
import unittest
import sqlite3
import catalog_api_v1 as api

class CatalogContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = pathlib.Path(self.tmp.name)
        rows = [{"id": str(i).zfill(3), "name": "Électricien bâtiment"} for i in range(125)]
        (root / "part.json").write_text(json.dumps(rows), encoding="utf8")
        (root / "partition-manifest.json").write_text(json.dumps({"partitions":[{"file":"part.json","domains":125}]}), encoding="utf8")
        db = root / "test.sqlite"
        self.assertEqual(api.build(root, db), 125)
        self.conn = sqlite3.connect(db)
        self.addCleanup(self.conn.close)

    def test_pagination(self):
        seen = []
        cursor = ""
        while cursor is not None:
            page = api.query(self.conn, "electricien", cursor, 30)
            seen.extend(x["id"] for x in page["items"])
            cursor = page["next"]
        self.assertEqual(len(seen), 125)
        self.assertEqual(len(set(seen)), 125)

    def test_planned_only(self):
        for row in api.query(self.conn)["items"]:
            self.assertEqual(row["status"], "Bientôt disponible")
            self.assertEqual(len(row["gammes"]), 3)

    def test_invalid_limits(self):
        for limit in (0, 101, -1):
            with self.assertRaises(ValueError):
                api.query(self.conn, limit=limit)

    def test_injection(self):
        self.assertEqual(api.query(self.conn, "' OR 1=1 --")["items"], [])
        self.assertEqual(self.conn.execute("SELECT count(*) FROM domains").fetchone()[0], 125)

if __name__ == "__main__":
    unittest.main()
