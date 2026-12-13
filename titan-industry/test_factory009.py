import unittest,tempfile,zipfile,subprocess,sys,json
from pathlib import Path
from factory009 import build
class Factory009Tests(unittest.TestCase):
    def test_batch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertEqual(len(build(root)),48)
            for p in root.glob('*.zip'):
                with zipfile.ZipFile(p) as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn('README.md',z.namelist())
                    if p.stem.endswith('-priority'):
                        target=root/p.stem
                        z.extractall(target)
                        data=json.loads(subprocess.check_output([sys.executable,str(target/'main.py'),str(target/'sample.csv')]))
                        self.assertEqual(data[0]['score'],9)
                        self.assertIn('error',data[2])
