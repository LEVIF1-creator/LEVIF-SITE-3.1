"""Factory commercial cache must follow Node source and exact audit evidence."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import factory


class CommerceAuditFingerprintTests(unittest.TestCase):
    def write_fixture(self,base):
        root=base/"flux"/"marketplace"
        (root/"vercel").mkdir(parents=True)
        (root/"audit_commerce.py").write_text("# fixture",encoding="utf8")
        (root/"vercel"/"transport.mjs").write_text("export const v=1;",encoding="utf8")
        fixture=base/"flux"/"telechargements"/"packs"/"FLUX-HORIZON-STOCK-V1.zip"
        fixture.parent.mkdir(parents=True)
        fixture.write_bytes(b"fixture")
        node=base/"node-runtime"
        node.write_bytes(b"runtime")
        return root,fixture,node

    def test_node_source_schema_fixture_and_runtime_invalidate_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve()
            root,fixture,node=self.write_fixture(base)
            with patch.object(factory.shutil,"which",return_value=str(node)):
                first=factory.commerce_audit_fingerprint(root)
                transport=root/"vercel"/"transport.mjs"
                transport.write_text("export const v=2;",encoding="utf8")
                self.assertNotEqual(first,factory.commerce_audit_fingerprint(root))
                transport.write_text("export const v=1;",encoding="utf8")
                self.assertEqual(first,factory.commerce_audit_fingerprint(root))
                schema=root/"vercel"/"schema.sql"
                schema.write_text("SELECT 1;",encoding="utf8")
                self.assertNotEqual(first,factory.commerce_audit_fingerprint(root))
                schema.unlink()
                html=root/"index.html"
                html.write_text("<main>fixture</main>",encoding="utf8")
                self.assertNotEqual(first,factory.commerce_audit_fingerprint(root))
                html.unlink()
                self.assertEqual(first,factory.commerce_audit_fingerprint(root))
                fixture.write_bytes(b"changed")
                self.assertNotEqual(first,factory.commerce_audit_fingerprint(root))
                fixture.write_bytes(b"fixture")
                self.assertEqual(first,factory.commerce_audit_fingerprint(root))
                node.write_bytes(b"new runtime")
                self.assertNotEqual(first,factory.commerce_audit_fingerprint(root))

    def test_stale_success_report_never_stamps_changed_sources(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve()
            root,_,_=self.write_fixture(base)
            state=base/"state";state.mkdir()
            report=state/"commerce-audit.json";stamp=state/"commerce-audit.sha256"
            fp="a"*64;old="b"*64
            good={"offline_tests_passed":True,"offline_python_tests_passed":True,
                  "offline_node_tests_passed":True,"commercial_activation":False,
                  "live_checkout_verified":False,"live_delivery_verified":False,
                  "tests_run":12,"failures":[],"errors":[],"skipped":[],"node_status":"passed",
                  "node_tests_run":20,"node_tests_passed":17,"node_tests_skipped":3,"node_database_tests_not_run":3}
            report.write_text(json.dumps({**good,"source_fingerprint":old}),encoding="utf8")
            stamp.write_text(old,encoding="utf8")
            with patch.object(factory,"ROOT",base),patch.object(factory,"STATE",state), \
                 patch.object(factory,"commerce_audit_fingerprint",return_value=fp), \
                 patch.object(factory.control_api,"private_staging_root",return_value=(state/"private","data_directory")):
                out=io.StringIO()
                with patch.object(factory.subprocess,"run",return_value=factory.subprocess.CompletedProcess([],0)), \
                     contextlib.redirect_stdout(out):
                    factory.commerce_audit()
                self.assertEqual(stamp.read_text(encoding="utf8"),old)
                self.assertEqual(json.loads(out.getvalue())["commerce_audit"],"failed")
                def success(*args,**kwargs):
                    report.write_text(json.dumps({**good,"source_fingerprint":fp}),encoding="utf8")
                    return factory.subprocess.CompletedProcess([],0)
                with patch.object(factory.subprocess,"run",side_effect=success),contextlib.redirect_stdout(io.StringIO()):
                    factory.commerce_audit()
                self.assertEqual(stamp.read_text(encoding="utf8"),fp)
                with patch.object(factory.subprocess,"run") as run:
                    factory.commerce_audit()
                    run.assert_not_called()
