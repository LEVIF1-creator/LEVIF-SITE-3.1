"""Synthetic aggregate-only proof of the existing offline commerce audit."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

import factory
import remote_diagnostics as diag


class CommerceAuditDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.now=2000000;self.fp="a"*64;self.state=Path("/fixture-state")
        self.sig=(1,2,300,(self.now-10)*1_000_000_000,(self.now-10)*1_000_000_000)
        self.good={"source_fingerprint":self.fp,"tests_run":33,"failures":[],"errors":[],"skipped":[],
            "offline_python_tests_passed":True,"offline_node_tests_passed":True,"offline_tests_passed":True,
            "node_status":"passed","node_tests_run":93,"node_tests_passed":90,"node_tests_skipped":3,
            "node_database_tests_not_run":3,"node_external_suites_not_run":["test_catalogue.mjs","test_blob_transfer.mjs"],
            "commercial_activation":False,"live_checkout_verified":False,"live_delivery_verified":False,
            "private_path":"PRIVATE_FIXTURE_PATH","secret":"PRIVATE_FIXTURE_SECRET"}

    def snapshot(self,report,stamp,*,current=None,changed=False):
        if isinstance(report,dict):report=json.dumps(report).encode()
        def local_read(path,maximum):
            value=report if path.name=="commerce-audit.json" else stamp
            if value is None:raise FileNotFoundError()
            return value,self.sig
        with patch.object(diag,"_commerce_read",side_effect=local_read), \
             patch.object(diag,"_commerce_file_signature",return_value=((3,)+self.sig[1:] if changed else self.sig)), \
             patch.object(factory,"commerce_audit_fingerprint",return_value=current or self.fp) as fingerprint:
            proof=diag.commerce_audit_snapshot(self.state,self.now)
            if fingerprint.called:fingerprint.assert_called_once_with(factory.ROOT/"flux"/"marketplace")
            return proof

    def test_exact_current_report_and_stamp_only_emit_counts(self):
        proof=self.snapshot(self.good,self.fp.encode())
        self.assertEqual(proof["status"],"passed")
        self.assertEqual((proof["python_tests"],proof["node_passed_tests"],proof["database_tests_not_run"]),(33,90,3))
        self.assertEqual(proof["external_suites_not_run"],2)
        self.assertEqual(proof["report_age"],10)
        self.assertFalse(proof["commercial_activation"])
        self.assertFalse(proof["live_checkout_verified"])
        self.assertFalse(proof["live_delivery_verified"])
        raw=json.dumps(proof)
        for private in (self.fp,"PRIVATE_FIXTURE_PATH","PRIVATE_FIXTURE_SECRET","test_catalogue.mjs"):
            self.assertNotIn(private,raw)
        self.assertLessEqual(len(zlib.compress(raw.encode(),9)),446)

    def test_missing_stale_pending_stamp_and_invalid_evidence_never_pass(self):
        checks=((None,None,None,"missing"),
            (self.good,self.fp.encode(),"b"*64,"stale"),
            ({k:v for k,v in self.good.items() if k!="source_fingerprint"},None,None,"stale"),
            (self.good,None,None,"pending_stamp"),
            (self.good,b"b"*64,None,"pending_stamp"),
            (self.good,b"invalid",None,"invalid_stamp"),
            (dict(self.good,commercial_activation=True),self.fp.encode(),None,"invalid_report"),
            (dict(self.good,node_tests_passed=89),self.fp.encode(),None,"invalid_report"),
            (b'{"source_fingerprint":"x","source_fingerprint":"y"}',None,None,"invalid_report"))
        for report,stamp,current,expected in checks:
            with self.subTest(expected=expected):
                proof=self.snapshot(report,stamp,current=current)
                self.assertEqual(proof["status"],expected)
                self.assertFalse(proof["commercial_activation"])
        self.assertEqual(self.snapshot(self.good,self.fp.encode(),changed=True)["status"],"deferred")

    def test_current_failure_cannot_be_hidden_by_old_success_stamp(self):
        failed=dict(self.good,offline_tests_passed=False,offline_node_tests_passed=False,
                    node_status="failed",node_tests_passed=89)
        proof=self.snapshot(failed,self.fp.encode())
        self.assertEqual(proof["status"],"failed")
        self.assertFalse(proof["offline_passed"])
        self.assertEqual(proof["node_passed_tests"],89)
        missing_node=dict(failed,node_status="unavailable",node_tests_run=0,node_tests_passed=0,node_tests_skipped=0)
        proof=self.snapshot(missing_node,None)
        self.assertEqual(proof["status"],"failed")
        self.assertEqual(proof["node_status"],"unavailable")

    def test_bounded_file_reader_reads_exact_bytes_and_does_not_change_record(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();path=root/"audit"
            path.write_bytes(b"fixture")
            body,sig=diag._commerce_read(path,8)
            self.assertEqual(body,b"fixture")
            self.assertEqual(sig,diag._commerce_file_signature(path))
            with self.assertRaises(ValueError):diag._commerce_read(path,2)
            self.assertEqual(path.read_bytes(),b"fixture")

    def test_optional_proof_encrypted_separately_and_sent_without_raw_report(self):
        proof=self.snapshot(self.good,self.fp.encode())
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve()
            with patch.object(diag,"commerce_audit_ready_for_state",return_value=True), \
                 patch.object(diag,"commerce_audit_snapshot",return_value=proof), \
                 patch.object(diag,"encrypt",side_effect=[{"schema":1,"ciphertext":"health"},{"schema":1,"ciphertext":"commerce"}]) as enc, \
                 patch.object(diag,"publish") as pub,patch.object(diag.time,"time",return_value=self.now):
                self.assertTrue(diag.tick(state,"token"))
                envelope=pub.call_args.args[0]
                self.assertEqual(envelope["commerce_audit"]["ciphertext"],"commerce")
                self.assertEqual(enc.call_args_list[-1].args[0],proof)
                self.assertNotIn(self.fp,json.dumps(envelope))
