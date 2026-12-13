import unittest,tempfile,zipfile,json
from pathlib import Path
from package_pilots import package
class PackageTests(unittest.TestCase):
    def test_packages(self):
        with tempfile.TemporaryDirectory() as d:
            manifest=package(d)
            self.assertEqual(len(manifest),3)
            for x in manifest:
                with zipfile.ZipFile(Path(d)/x['file']) as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn('README.md',z.namelist())
            with zipfile.ZipFile(Path(d)/'make-capacity-report.zip') as z:
                self.assertEqual(len(json.loads(z.read('blueprint.json'))['flow']),1)
