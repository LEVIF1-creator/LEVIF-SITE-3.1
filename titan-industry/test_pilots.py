import unittest, tempfile, subprocess, sys, json
from pathlib import Path
from generate_pilots import generate
class PilotTests(unittest.TestCase):
    def test_generation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            report=generate(root)
            self.assertEqual(len(report),7)
            self.assertTrue(all(x['status'] in ('source_review','collision_review') for x in report))
            p=root/'battery-diagnostics'
            data=json.loads(subprocess.check_output([sys.executable,str(p/'main.py'),str(p/'sample.csv')]))
            self.assertEqual(data[0]['capacity_ratio'],.8)
            self.assertIn('error',data[1])
            page=(root/'materials-catalogue/index.html').read_text()
            self.assertEqual(page.count('<article '),3)
            self.assertIn('addEventListener',page)
if __name__=='__main__':unittest.main()
