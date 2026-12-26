"""Offline audit regressions: expected skips, no inherited credentials or false passes."""
import pathlib
import subprocess
import unittest
from unittest.mock import patch

import audit_commerce as audit


def tap_fixture():
    skips="\n".join(f"ok {i} - {name} # SKIP" for i,name in enumerate(sorted(audit.DATABASE_TESTS),1))
    return skips+"\n# tests 12\n# pass 9\n# fail 0\n# cancelled 0\n# skipped 3\n# todo 0\n"


class OfflineCommerceAuditTests(unittest.TestCase):
    def test_exact_database_skips_only_and_tap_consistency(self):
        valid=tap_fixture()
        self.assertTrue(audit.tap_summary(valid)["complete"])
        for bad in (valid.replace("# pass 9","# pass 0"),
                    valid.replace("# pass 9","# pass 8"),
                    valid.replace("# fail 0","# fail 1"),
                    valid.replace("# tests 12","# tests 11"),
                    valid.replace("# todo 0","# todo 1"),
                    valid.replace("PostgreSQL real schema and registry constraints","Unexpected skipped test"),
                    valid.replace("# skipped 3","# skipped 4")):
            self.assertFalse(audit.tap_summary(bad)["complete"],bad)
        self.assertIsNone(audit.tap_summary(valid+"# tests 12\n"))
        self.assertIsNone(audit.tap_summary("nothing"))

    def test_node_process_is_bounded_and_credentials_are_not_inherited(self):
        fake_root=pathlib.Path("/fixture-root")
        result=subprocess.CompletedProcess(["node"],0,stdout=tap_fixture(),stderr="")
        with patch.object(audit.shutil,"which",return_value="fixture-node"), \
             patch.object(pathlib.Path,"is_file",return_value=True), \
             patch.object(audit,"private_test_root",return_value=fake_root), \
             patch.object(audit.tempfile,"TemporaryDirectory") as tm, \
             patch.object(audit.subprocess,"run",return_value=result) as run, \
             patch.dict(audit.os.environ,{"FLUX_TEST_DATABASE_URL":"fixture-database",
                 "STRIPE_SECRET_KEY":"fixture-key","FLUX_GITHUB_RELEASE_TOKEN":"fixture-token",
                 "NODE_OPTIONS":"fixture-node-options","HTTP_PROXY":"fixture-proxy","PATH":"fixture-path"}):
            tm.return_value.__enter__.return_value=str(fake_root/"temp")
            status=audit.local_node_audit(root=fake_root)
            self.assertTrue(status["offline_node_tests_passed"])
            self.assertEqual(status["node_tests_passed"],9)
            args,kwargs=run.call_args
            self.assertIn("--test-concurrency=1",args[0])
            self.assertIn("--test-reporter=tap",args[0])
            self.assertEqual(len(args[0]),4+len(audit.NODE_TESTS))
            self.assertEqual(kwargs["timeout"],audit.NODE_TIMEOUT_SECONDS)
            self.assertEqual(kwargs["env"]["PATH"],"fixture-path")
            self.assertEqual(kwargs["env"]["TMPDIR"],str(fake_root/"temp"))
            for key in ("FLUX_TEST_DATABASE_URL","STRIPE_SECRET_KEY","FLUX_GITHUB_RELEASE_TOKEN",
                        "NODE_OPTIONS","HTTP_PROXY"):
                self.assertNotIn(key,kwargs["env"])
            run.assert_called_once()

    def test_missing_node_or_source_is_not_a_pass(self):
        with patch.object(audit.shutil,"which",return_value=None), \
             patch.object(audit.subprocess,"run") as run:
            self.assertFalse(audit.local_node_audit()["offline_node_tests_passed"])
            run.assert_not_called()
        with patch.object(audit.shutil,"which",return_value="fixture-node"), \
             patch.object(pathlib.Path,"is_file",return_value=False), \
             patch.object(audit.subprocess,"run") as run:
            self.assertEqual(audit.local_node_audit()["node_status"],"suite_incomplete")
            run.assert_not_called()

    def test_node_exit_error_or_invalid_summary_cannot_pass(self):
        for result in (subprocess.CompletedProcess(["node"],1,stdout=tap_fixture(),stderr=""),
                       subprocess.CompletedProcess(["node"],0,stdout="invalid",stderr=""),
                       subprocess.CompletedProcess(["node"],0,stdout=tap_fixture().replace("# fail 0","# fail 1"),stderr="")):
            with patch.object(audit.shutil,"which",return_value="fixture-node"), \
                 patch.object(pathlib.Path,"is_file",return_value=True), \
                 patch.object(audit,"private_test_root",return_value=pathlib.Path("/fixture-root")), \
                 patch.object(audit.tempfile,"TemporaryDirectory"), \
                 patch.object(audit.subprocess,"run",return_value=result):
                self.assertFalse(audit.local_node_audit()["offline_node_tests_passed"])

    def test_combined_gate_requires_node_and_python_and_never_activates(self):
        for node_passed in (False,True):
            suite=unittest.TestSuite([unittest.FunctionTestCase(lambda:None)])
            with patch.object(audit.unittest.defaultTestLoader,"discover",return_value=suite), \
                 patch.object(audit,"local_node_audit",return_value={"offline_node_tests_passed":node_passed}):
                status=audit.audit()
            self.assertEqual(status["offline_tests_passed"],node_passed)
            self.assertTrue(status["offline_python_tests_passed"])
            self.assertFalse(status["commercial_activation"])
            self.assertFalse(status["live_checkout_verified"])
            self.assertFalse(status["live_delivery_verified"])
