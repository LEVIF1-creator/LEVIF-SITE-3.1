import unittest
from unittest.mock import patch
import local_runner as runner

class RunnerTests(unittest.TestCase):
    def test_unknown_agent(self):
        with self.assertRaises(ValueError):
            runner.run("../secret", "model", "task")
    def test_inventory(self):
        self.assertIn("planner", runner.agents())
        if (runner.ROOT / "ecc-source").is_dir():
            self.assertEqual(len(runner.agents()),72)
    @patch("local_runner.request")
    def test_missing_model(self, request):
        request.return_value = {"models":[]}
        with self.assertRaises(ValueError):
            runner.run("planner", "missing", "task")
    @patch("local_runner.request")
    def test_advisory_call(self, request):
        request.side_effect = [{"models":[{"name":"local"}]}, {"message":{"content":"plan"}}]
        self.assertEqual(runner.run("planner","local","test"),"plan")
        self.assertEqual(request.call_args.args[0],"/api/chat")
        self.assertNotIn("tools",request.call_args.args[1])
if __name__ == "__main__":
    unittest.main()
