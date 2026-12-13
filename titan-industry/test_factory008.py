import unittest,tempfile,zipfile,subprocess,sys,json
from pathlib import Path
from factory008 import build
class Factory008Tests(unittest.TestCase):
    def test_batch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertEqual(len(build(root)),24)
            for p in root.glob('*.zip'):
                with zipfile.ZipFile(p) as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn('README.md',z.namelist())
                    if p.stem.endswith('-python'):
                        target=root/p.stem
                        z.extractall(target)
                        data=json.loads(subprocess.check_output([sys.executable,str(target/'main.py'),str(target/'sample.csv')]))
                        self.assertEqual(len(data),3)
                        self.assertIn('alert',data[0])
                        self.assertIn('error',data[2])
                    else:
                        page=z.read('index.html').decode()
                        marker={'catalogue':'id="q"','planning':'id="day"','estimate':'id="qty"'}[p.stem.split('-')[-1]]
                        self.assertIn(marker,page)
