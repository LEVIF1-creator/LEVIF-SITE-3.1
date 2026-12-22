"""Process-level launch contention; no real manufacturing, API calls or credentials."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent
SCRIPT = """
import sys, time
from pathlib import Path
import factory
mode = sys.argv[1]
def fake():
    print('fixture entered', flush=True)
    (factory.STATE / 'entered.txt').write_text('fixture', encoding='utf-8')
    if mode == 'hold':
        time.sleep(60)
    if mode == 'raise':
        raise RuntimeError('fixture exception')
factory.integrated_cycle = fake
sys.argv = ['factory.py', '--progressive']
raise SystemExit(factory.main())
"""


class CycleLockTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / "state"
        self.state.mkdir()

    def spawn(self, mode, state=None):
        env = dict(os.environ, FLUX_TITAN_DATA=str(state or self.state),
                   PYTHONDONTWRITEBYTECODE="1")
        return subprocess.Popen([sys.executable, "-c", SCRIPT, mode], cwd=HERE,
                                env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    
    def invoke(self, mode, state=None):
        proc = self.spawn(mode, state)
        out, err = proc.communicate(timeout=15)
        return proc.returncode, out, err

    def stop(self, proc):
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=15)

    def test_contention_and_crash_release_without_removing_lock(self):
        owner = self.spawn("hold")
        self.addCleanup(self.stop, owner)
        entered = self.state / "entered.txt"
        deadline = time.monotonic() + 15
        while not entered.exists() and owner.poll() is None and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertTrue(entered.exists(), "owner did not reach guarded action")
        report = self.state / "integrated-cycle.json"
        report.write_text("owner-only", encoding="utf-8")
        rc, out, err = self.invoke("normal")
        self.assertEqual(rc, 75, err)
        self.assertEqual(json.loads(out), {"phase":"cycle_already_running","exit_code":75})
        self.assertEqual(report.read_text(encoding="utf-8"), "owner-only")
        self.assertEqual(self.invoke("normal", self.state.parent / "other")[0], 0)
        self.stop(owner)
        self.assertTrue((self.state / "cycle.lock").exists())
        self.assertEqual(self.invoke("normal")[0], 0)

    def test_exception_releases_lock(self):
        self.assertNotEqual(self.invoke("raise")[0], 0)
        self.assertEqual(self.invoke("normal")[0], 0)

    def test_unavailable_lock_fails_closed(self):
        (self.state / "cycle.lock").mkdir()
        rc, out, err = self.invoke("normal")
        self.assertEqual(rc, 1, err)
        self.assertEqual(json.loads(out), {"phase":"cycle_lock_unavailable","exit_code":1})
        self.assertFalse((self.state / "entered.txt").exists())


if __name__ == "__main__":
    unittest.main()
