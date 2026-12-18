import unittest
from unittest.mock import patch
import supervisor as s

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.db=s.connect(":memory:")
    def tearDown(self):
        self.db.close()
    @patch("supervisor.local_runner.run",return_value="advice")
    def test_review_gate(self,run):
        s.enqueue(self.db,"planner","local","test")
        self.assertTrue(s.work_once(self.db))
        self.assertEqual(self.db.execute("SELECT status,result FROM jobs").fetchone(),("review_required","advice"))
        self.assertFalse(s.work_once(self.db))
    @patch("supervisor.local_runner.run",side_effect=TimeoutError)
    def test_retry_limit(self,run):
        s.enqueue(self.db,"planner","local","test")
        for _ in range(3):
            self.assertTrue(s.work_once(self.db))
        self.assertFalse(s.work_once(self.db))
        self.assertEqual(self.db.execute("SELECT status,attempts FROM jobs").fetchone(),("failed",3))
    @patch("supervisor.local_runner.run",return_value="recovered")
    def test_expired_lease(self,run):
        s.enqueue(self.db,"planner","local","test")
        with self.db:
            self.db.execute("UPDATE jobs SET status='running',lease=0,attempts=1")
        self.assertTrue(s.work_once(self.db))
        self.assertEqual(self.db.execute("SELECT status,attempts FROM jobs").fetchone(),("review_required",2))
class ProductionTests(unittest.TestCase):
    def test_persistent_retry_and_skip_existing(self):
        import json,tempfile
        from pathlib import Path
        from continuous import production_once
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"production-queue.json").write_text(json.dumps({"lots":[
                {"id":"001","status":"validated","lanes":{"python":{"script":"package001.py","artifact":123}}},
                {"id":"002","status":"ready","lanes":{"python":{"script":"package002.py"}}}
            ]}))
            for _ in range(3):
                db=s.connect(root/"queue.sqlite3")
                try:
                    with patch("continuous.stage_registered",side_effect=ValueError("gate rejected")) as build:
                        self.assertTrue(production_once(root,root/"staging",db))
                        build.assert_called_once_with(root,root/"staging","002","python")
                finally:
                    db.close()
            db=s.connect(root/"queue.sqlite3")
            try:
                self.assertFalse(production_once(root,root/"staging",db))
                self.assertEqual(db.execute("SELECT lot,attempts,status FROM builds").fetchall(),[("002",3,"failed")])
            finally:
                db.close()
if __name__=="__main__":
    unittest.main()
