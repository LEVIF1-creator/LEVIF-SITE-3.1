import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from quality_gate import audit

class QualityTests(unittest.TestCase):
    def test_valid_and_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"product.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("README.md","test")
            item={"id":"product","archive":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
            self.assertEqual(audit(d,[item]),[])
            self.assertTrue(audit(d,[item,item]))
            self.assertTrue(audit(d,[dict(item,sha256="wrong")]))
    def test_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("../outside","test")
            self.assertTrue(audit(d,[{"id":"bad","archive":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}]))
