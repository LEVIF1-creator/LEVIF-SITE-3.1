import json
from pathlib import Path
import tempfile
import unittest
from isolated_cycle import progress

class IsolatedCycleTest(unittest.TestCase):
    def test_only_current_process_heartbeat_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            report = data / "integrated-cycle.json"
            report.write_text(json.dumps({"pid": 42, "updated_at": 200, "current_stage": "production"}))
            self.assertEqual(progress(data, 42, 100, 300)["stage"], "production")
            self.assertIsNone(progress(data, 43, 100, 300)["stage"])
            self.assertIsNone(progress(data, 42, 201, 300)["stage"])
            self.assertTrue(progress(data, 42, 100, 6000)["suspected_stall"])
            self.assertFalse(progress(data, 42, 100, 300)["suspected_stall"])
