import json
import tempfile
import unittest
from pathlib import Path
import supervisor
from production_review import submit

class ProductionReviewTests(unittest.TestCase):
    def test_registered_source_and_deduplication(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"package.py").write_text("print(1)")
            (p/"production-queue.json").write_text(json.dumps({"lots":[{"id":"001","lanes":{"python":{"script":"package.py"}}}]}))
            db=supervisor.connect(":memory:")
            try:
                self.assertEqual(submit(p,db,"local"),1)
                self.assertEqual(submit(p,db,"local"),0)
                self.assertIn("print(1)",db.execute("SELECT task FROM jobs").fetchone()[0])
            finally:
                db.close()

    def test_missing_lot_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"production-queue.json").write_text(json.dumps({"lots":[{"id":"057","python_status":"awaiting distinct specifications","lanes":{}}]}))
            with supervisor.connect(":memory:") as db:
                self.assertEqual(submit(p,db,"local"),8)
                self.assertEqual(submit(p,db,"local"),0)
                db.execute("UPDATE jobs SET status='review_required',result='example specification' WHERE id=1")
                self.assertEqual(submit(p,db,"local"),1)
                self.assertEqual(submit(p,db,"local"),0)
                self.assertEqual(db.execute("SELECT agent FROM jobs WHERE id=9").fetchone()[0],"python-reviewer")
