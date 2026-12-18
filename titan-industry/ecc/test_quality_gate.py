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

    def test_real_manifest_adapter(self):
        import json
        from quality_gate import verify_generated
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"product.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("README.md","test")
            row={"file":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"sample_and_error_test":"passed"}
            m=Path(d)/"manifest.json"
            m.write_text(json.dumps([row]))
            self.assertEqual(len(verify_generated(d,"python",1)),1)
            with self.assertRaises(ValueError):
                verify_generated(d,"python",2)
            row["sha256"]="invalid"
            m.write_text(json.dumps([row]))
            with self.assertRaises(ValueError):
                verify_generated(d,"python",1)

    def test_existing_lane_cannot_be_reproduced_automatically(self):
        import json
        from quality_gate import stage_registered
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"package001.py").write_text("raise RuntimeError('must not execute')")
            (p/"production-queue.json").write_text(json.dumps({"lots":[{"id":"001","status":"validated","lanes":{"python":{"script":"package001.py","artifact":1,"count":1}}}]}))
            with self.assertRaisesRegex(ValueError,"not approved"):
                stage_registered(p,p/"staging","001","python")
