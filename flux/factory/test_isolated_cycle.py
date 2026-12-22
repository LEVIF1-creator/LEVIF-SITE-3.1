import json
from pathlib import Path
import tempfile
import unittest
from isolated_cycle import progress, final_status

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

    def test_substage_progress_is_bound_to_pid_and_current_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / "integrated-cycle.json").write_text(json.dumps(
                {"pid": 42, "updated_at": 200, "current_stage": "design_and_build"}))
            sub = data / "design-status.json"
            def write(pid, stamp):
                sub.write_text(json.dumps({"pid": pid, "updated_at": stamp, "step": "queue_and_build"}))
            write(42, 5900)
            result = progress(data, 42, 100, 6000)
            self.assertFalse(result["suspected_stall"])
            self.assertEqual(result["stage_age_seconds"], 5800)
            self.assertEqual(result["progress_age_seconds"], 100)
            self.assertEqual(result["progress_detail"], "queue_and_build")
            for pid, stamp in [(43, 5900), (42, 199), (42, 6001)]:
                write(pid, stamp)
                self.assertTrue(progress(data, 42, 100, 6000)["suspected_stall"])
            sub.write_text("invalid")
            self.assertTrue(progress(data, 42, 100, 6000)["suspected_stall"])

    def test_terminal_status_requires_current_complete_report(self):
        names = ("design_and_build", "production", "inventory_and_publication",
                 "storage", "commerce_tests", "sales_preparation", "capacity")
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            report = dict(pid=42, started_at=101, updated_at=200, current_stage=None,
                          phase="cycle_finished",
                          stages={name: {"status": "returned"} for name in names})
            def evaluate(**fields):
                (data / "integrated-cycle.json").write_text(json.dumps({**report, **fields}))
                return final_status(data, 42, 100, 300, 0)
            self.assertEqual(evaluate(), ("cycle_finished", 0, {}))
            self.assertEqual(evaluate(phase="paused"), ("paused", 0, {}))
            self.assertEqual(evaluate(phase="paused_low_disk", stages={}), ("paused_low_disk", 0, {}))
            for fields in ({"pid": 43}, {"started_at": 99}, {"updated_at": 301},
                           {"phase": "running"}, {"current_stage": "production"},
                           {"stages": {}}, {"stages": {**report["stages"], "production": {"status": "running"}}}):
                self.assertEqual(evaluate(**fields), ("cycle_failed", 1, {"reason": "terminal_report_unverified"}))
            stages = {**report["stages"], "production": {"status": "failed"}}
            self.assertEqual(evaluate(stages=stages), ("cycle_failed", 1,
                         {"reason": "stage_failed", "failed_stages": ["production"]}))
            self.assertEqual(final_status(data, 42, 100, 300, 1),
                             ("cycle_failed", 1, {"reason": "stage_failed", "failed_stages": ["production"]}))
            (data / "integrated-cycle.json").unlink()
            self.assertEqual(final_status(data, 42, 100, 300, 0),
                             ("cycle_failed", 1, {"reason": "terminal_report_unverified"}))
            self.assertEqual(final_status(data, 42, 100, 300, 7),
                             ("cycle_failed", 7, {"reason": "worker_exit"}))
