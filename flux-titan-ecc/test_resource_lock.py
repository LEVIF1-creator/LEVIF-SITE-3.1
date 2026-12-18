import tempfile
import unittest
from pathlib import Path
from resource_lock import reservation

class LockTests(unittest.TestCase):
    def test_exclusion_and_release(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"shared.sqlite"
            with reservation(p,"RIKO") as acquired:
                self.assertTrue(acquired)
                with reservation(p,"FLUX") as other:
                    self.assertFalse(other)
            with reservation(p,"FLUX") as acquired:
                self.assertTrue(acquired)
if __name__=="__main__":
    unittest.main()
