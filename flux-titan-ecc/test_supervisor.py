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
if __name__=="__main__":
    unittest.main()
