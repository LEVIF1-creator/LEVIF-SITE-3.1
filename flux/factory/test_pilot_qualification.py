import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import pilot_qualification as p

class PilotQualificationTests(unittest.TestCase):
    def make(self,state):
        sku="FLUX-PY-INNOV-"+"A"*64
        target=state/"output"/"utilities"/(sku+".zip")
        target.parent.mkdir(parents=True)
        code=b"print('PRIVATE FIXTURE CONTENT')"
        with zipfile.ZipFile(target,"w") as z:
            z.writestr("app.py",code)
            z.writestr("README.txt","private text")
        digest=hashlib.sha256(target.read_bytes()).hexdigest()
        cfg=state/"pilot.json"
        cfg.write_text(json.dumps({"schema":1,"sku":sku,"sha256":digest}))
        evidence={"sha256":digest,"bytes":target.stat().st_size,"runtime_fixture_passed":True,
            "archive_integrity_passed":True,"syntax_checked":True,"privacy_screen_passed":True,
            "documentation_present":True,"license_file_present":False,"windows_launcher":False,
            "runtime_checks":list(p.CHECKS)}
        queue={"schema":1,"items":[{"sku":sku,"status":"functional_candidate_business_review_required",
            "archive_digests":[digest],"sale_enabled":False,"evidence":[evidence]}]}
        (state/"qualification-queue.json").write_text(json.dumps(queue))
        return cfg,target,digest,code,queue

    def test_exact_hash_and_flags_not_raw_content(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            cfg,target,digest,code,queue=self.make(state)
            with patch.object(p,"PILOT_FILE",cfg):
                receipt=p.receipt(state,123)
            self.assertEqual(receipt["status"],"exact_technical_evidence")
            self.assertEqual(receipt["sha256"],digest)
            self.assertEqual(receipt["source_sha256"],hashlib.sha256(code).hexdigest())
            self.assertEqual(receipt["flags"],[True,True,True,True,True,False,False])
            self.assertEqual(receipt["checks"],[True]*6)
            self.assertNotIn("PRIVATE",json.dumps(receipt))
            self.assertNotIn("private text",json.dumps(receipt))
            self.assertNotIn(str(target),json.dumps(receipt))

    def test_exact_cipher_receipt_no_key_or_content_transmitted(self):
        import zlib
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            cfg,target,digest,code,queue=self.make(state)
            sku=target.stem
            ident=hashlib.sha256(json.dumps([sku,"v1",digest],separators=(",",":")).encode()).hexdigest()
            encrypted=state/"commerce-staging"/"encrypted"
            encrypted.mkdir(parents=True)
            file=ident+".fluxenc";obj=encrypted/file
            # A local receipt binds the ciphertext hash/length; the crypto
            # engine's existing tests separately verify actual GCM readback.
            obj.write_bytes(b"FLUXENC1"+b"x"*(target.stat().st_size+28))
            cipher=hashlib.sha256(obj.read_bytes()).hexdigest()
            proof={"format":"FLUXENC1","sku":sku,"version":"v1","sha256":digest,"encryptedSha256":cipher,
                "bytes":obj.stat().st_size,"file":file,"paymentEnabled":False}
            (encrypted/(ident+".json")).write_text(json.dumps(proof))
            (state/"sales-status.json").write_text(json.dumps({"encrypted_staging":{"counts":{"encrypted":20,"verified_existing":1,"queued":4,"deferred":0}}}))
            import factory_control
            with patch.object(p,"PILOT_FILE",cfg),patch.object(factory_control,"private_staging_root",return_value=(state/"commerce-staging","test_fixture")):
                report=p.receipt(state,123)
                self.assertEqual(report["cipher_status"],"exact_local_receipt")
                self.assertEqual(report["cipher_sha256"],cipher)
                self.assertEqual(report["cipher_bytes"],target.stat().st_size+36)
                self.assertEqual(report["cipher_batch"],[20,1,4,0])
                self.assertFalse(report["provenance"]["compiler_match"])
                self.assertLessEqual(len(zlib.compress(json.dumps(report,separators=(",",":")).encode(),9)),446)
                self.assertNotIn(str(encrypted),json.dumps(report))
                obj.write_bytes(b"FLUXENC1"+b"y"*(target.stat().st_size+28))
                after=p.receipt(state,124)
                self.assertEqual(after["cipher_status"],"cipher_conflict")
                self.assertNotIn("cipher_sha256",after)

    def test_compiler_provenance_matches_read_only_approved_contract(self):
        import sqlite3,build_utilities,titan_innovation
        from contextlib import closing
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            spec={"kind":"audit","checks":["date_order","reference_match"]}
            raw=json.dumps(spec,sort_keys=True,separators=(",",":"))
            key=hashlib.sha256(raw.encode()).hexdigest()
            sku="FLUX-PY-INNOV-"+key.upper()
            header,columns,fixture,expected,body=titan_innovation.COMPILERS["audit"](spec)
            code=build_utilities.source(header,columns,body).encode("utf8")
            with closing(sqlite3.connect(state/"titan-queue.db")) as db:
                db.execute("CREATE TABLE innovation_needs(id TEXT,contract TEXT,status TEXT)")
                db.execute("INSERT INTO innovation_needs VALUES(?,?,?)",(key,raw,"design_approved"));db.commit()
            proof=p.source_provenance(state,sku,code)
            self.assertEqual(proof,{"stdlib_only":True,"compiler_match":True,"approved_contract":True})
            self.assertFalse(p.source_provenance(state,sku,code+b"\nimport nonexistent_external_package")["compiler_match"])
            self.assertFalse(p.source_provenance(state,sku,code+b"\nimport nonexistent_external_package")["stdlib_only"])

    def test_conflict_and_modified_archive_fail_closed(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            cfg,target,digest,code,queue=self.make(state)
            queue["items"][0]["archive_digests"].append("b"*64)
            (state/"qualification-queue.json").write_text(json.dumps(queue))
            with patch.object(p,"PILOT_FILE",cfg):
                self.assertEqual(p.receipt(state)["status"],"evidence_pending")
                with zipfile.ZipFile(target,"a") as z:z.writestr("other","modified")
                self.assertEqual(p.receipt(state)["status"],"digest_mismatch")
                target.unlink()
                self.assertIsNone(p.receipt(state))
if __name__=="__main__":unittest.main()

