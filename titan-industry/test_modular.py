import unittest,tempfile,zipfile,subprocess,sys,json
from pathlib import Path
from modular_factory import build
class ModularTests(unittest.TestCase):
    def test_batch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertEqual(len(build(root)),12)
            for p in root.glob('*.zip'):
                with zipfile.ZipFile(p) as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn('README.md',z.namelist())
                    if p.stem.startswith('python'):
                        target=root/p.stem
                        z.extractall(target)
                        data=json.loads(subprocess.check_output([sys.executable,str(target/'main.py'),str(target/'sample.csv')]))
                        metric,value={'python-capacity':('ratio',.8),'python-stock':('shortfall',20),'python-budget':('variance',-20)}[p.stem]
                        self.assertEqual(data[0][metric],value)
                        self.assertIn('error',data[1])
                    else:
                        page=z.read('index.html').decode()
                        self.assertEqual(page.count('<article>'),3)
                        self.assertEqual('id="q"' in page,not p.stem.endswith('essentiel'))
                        self.assertEqual('id="qty"' in page,p.stem.endswith('prestige'))
