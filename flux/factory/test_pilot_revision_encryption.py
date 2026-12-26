"""Pilot delivery proofs: all data is synthetic, no customer file or network."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import pilot_qualification as pilot


def fixture_zip(sku,version,original):
    code=b"print('synthetic fixture')\n"
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as archive:
        archive.writestr("app.py",code)
        archive.writestr("FLUX-FILIATION.json",json.dumps({
            "sku":sku,"revision":version,"original_sha256":original,
            "original_source_sha256":"a"*64,"candidate_source_sha256":hashlib.sha256(code).hexdigest(),
            "payment_enabled":False}))
    return buf.getvalue()


class PilotRevisionEncryptionTests(unittest.TestCase):
    def setUp(self):
        self.sku,self.original=next(iter(pilot.PILOT_ENCRYPTION_TARGETS.items()))
        self.version="legacy-safe2"
        self.candidate="b"*64
        self.cipher="c"*64
        self.target=Path("/fixture/commerce-staging")
        self.source=self.target.parent/"legacy-titan-revisions"/(self.sku+"-"+self.version+".zip")
        self.now=2_000_000
        self.bytes=500
        self.receipt={"format":"FLUXENC1","sku":self.sku,"version":self.version,"sha256":self.candidate,
            "encryptedSha256":self.cipher,"bytes":self.bytes+36,
            "file":pilot.pilot_encryption_id(self.sku,self.version,self.candidate)+".fluxenc","paymentEnabled":False}
        self.proof={"cipher_status":"exact_local_receipt","cipher_sha256":self.cipher,"cipher_bytes":self.bytes+36}

    def test_exact_lineage_and_current_revision_required(self):
        raw=fixture_zip(self.sku,self.version,self.original)
        digest=hashlib.sha256(raw).hexdigest()
        with patch("archive_key_windows.private_path",side_effect=lambda p:Path(p)), \
             patch("archive_key_windows.bounded",return_value=raw):
            self.assertEqual(pilot.pilot_plain_candidate(self.target,self.sku,self.version,digest,self.source),len(raw))
            self.assertIsNone(pilot.pilot_plain_candidate(self.target,self.sku,self.version,"f"*64,self.source))
            self.assertIsNone(pilot.pilot_plain_candidate(self.target,self.sku,self.version,digest,self.source.with_name("wrong.zip")))
            self.assertIsNone(pilot.pilot_plain_candidate(self.target,self.sku,"v1",digest,self.source))
        bad=fixture_zip(self.sku,self.version,"d"*64)
        with patch("archive_key_windows.private_path",side_effect=lambda p:Path(p)), \
             patch("archive_key_windows.bounded",return_value=bad):
            self.assertIsNone(pilot.pilot_plain_candidate(self.target,self.sku,self.version,hashlib.sha256(bad).hexdigest(),self.source))

    def test_local_record_only_after_exact_revision_cipher(self):
        with patch("archive_key_windows.private_path",side_effect=lambda p:Path(p)), \
             patch.object(pilot,"pilot_plain_candidate",return_value=self.bytes), \
             patch.object(pilot,"exact_encrypted_receipt",return_value=self.proof) as cipher, \
             patch.object(pilot,"receipt_ledger",return_value={"revision":1,"products":{}}), \
             patch.object(pilot,"write_receipt_ledger",return_value=True) as write:
            self.assertTrue(pilot.record_pilot_encryption(Path("/fixture"),self.target,self.sku,self.version,self.candidate,self.source,self.receipt,now=self.now))
            cipher.assert_called_once_with(Path("/fixture"),self.sku,self.candidate,self.bytes,version=self.version)
            path,revision,records=write.call_args.args
            self.assertEqual(path,self.target/"pilot-revision-encryption.json")
            item=records[pilot.pilot_encryption_id(self.sku,self.version,self.candidate)]
            self.assertEqual(item["candidate_sha256"],self.candidate)
            self.assertEqual(item["gcm_verified_at"],self.now)
            self.assertFalse(item["delivery_authorized"])
            self.assertFalse(item["payment_enabled"])
            for bad in (dict(self.receipt,version="v1"),dict(self.receipt,encryptedSha256="e"*64),dict(self.receipt,paymentEnabled=True)):
                write.reset_mock()
                self.assertFalse(pilot.record_pilot_encryption(Path("/fixture"),self.target,self.sku,self.version,self.candidate,self.source,bad,now=self.now))
                write.assert_not_called()

    def test_batch_counts_only_fresh_exact_cipher_bound_to_same_revision(self):
        rec={"sku":self.sku,"version":self.version,"original_sha256":self.original,
            "candidate_sha256":self.candidate,"cipher_sha256":self.cipher,"cipher_bytes":self.bytes+36,
            "plain_bytes":self.bytes,"gcm_verified_at":self.now,"payment_enabled":False,"delivery_authorized":False}
        ident=pilot.pilot_encryption_id(self.sku,self.version,self.candidate)
        candidates=[(self.sku,self.version,self.candidate,self.source)]
        with patch("archive_key_windows.private_path",side_effect=lambda p:Path(p)), \
             patch.object(pilot,"pilot_plain_candidate",return_value=self.bytes), \
             patch.object(pilot,"receipt_ledger",return_value={"revision":1,"products":{ident:rec}}), \
             patch.object(pilot,"exact_encrypted_receipt",return_value=self.proof) as cipher:
            report=pilot.pilot_encryption_batch(Path("/fixture"),self.target,candidates,now=self.now)
            self.assertEqual((report["expected"],report["conditioned_mask"],report["gcm_mask"]),(11,1,1))
            self.assertEqual((report["conditioned"],report["gcm_verified"]),(1,1))
            self.assertNotIn("cipher_sha256",report)
            self.assertFalse(report["delivery_authorized"])
            rec["gcm_verified_at"]=self.now-pilot.PILOT_GCM_MAX_AGE-1
            self.assertEqual(pilot.pilot_encryption_batch(Path("/fixture"),self.target,candidates,now=self.now)["gcm_verified"],0)
            rec["gcm_verified_at"]=self.now
            cipher.return_value={"cipher_status":"cipher_conflict"}
            self.assertEqual(pilot.pilot_encryption_batch(Path("/fixture"),self.target,candidates,now=self.now)["gcm_verified"],0)
            self.assertIsNone(pilot.pilot_encryption_batch(Path("/fixture"),self.target,candidates*2,now=self.now))

    def test_heartbeat_rejects_stale_inconsistent_or_private_fields(self):
        report={"v":1,"kind":"pilot_revision_encryption","t":self.now,"expected":11,
            "conditioned":1,"gcm_verified":1,"conditioned_mask":1,"gcm_mask":1,
            "payment_enabled":False,"delivery_authorized":False}
        for item,expected in ((report,True),(dict(report,t=self.now-7201),False),
                              (dict(report,gcm_mask=2),False),(dict(report,gcm_verified=2),False),
                              (dict(report,cipher_sha256=self.cipher),False),(dict(report,delivery_authorized=True),False)):
            with patch.object(pilot,"read",return_value={"encrypted_staging":{"status":"local_preparation_complete","pilot_revisions":item}}):
                self.assertEqual(pilot.pilot_encryption_heartbeat(Path("/fixture"),now=self.now) is not None,expected)


class PilotRevisionRealGCMBridgeTests(unittest.TestCase):
    @unittest.skipUnless(__import__("shutil").which("node"),"Node required for existing encryption bridge")
    def test_existing_factory_gcm_readback_records_revision_but_rejects_tamper(self):
        import factory
        import archive_key_windows as keys
        import legacy_titan_qualification as legacy
        import build_apps
        sku,original=next(iter(pilot.PILOT_ENCRYPTION_TARGETS.items()));version="legacy-safe2"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/"state";state.mkdir()
            stage=state/"commerce-staging";stage.mkdir()
            revisions=state/"legacy-titan-revisions";revisions.mkdir()
            source=revisions/(sku+"-"+version+".zip")
            raw=fixture_zip(sku,version,original);source.write_bytes(raw)
            digest=hashlib.sha256(raw).hexdigest()
            staging={"transfer_manifest_status":"ready","local_staging_root":str(stage),"items":[]}
            with patch.object(factory,"STATE",state),patch.object(keys,"explicitly_enabled",return_value=True), \
                 patch.object(keys,"resolve_key",return_value=("ready","a"*64)), \
                 patch.object(legacy,"private_encryption_candidates",return_value=[(sku,version,digest,source)]), \
                 patch.object(build_apps,"private_ui_candidates",return_value=[]):
                result=factory.encrypted_staging_preflight(staging)
                self.assertEqual(result["counts"].get("revision_encrypted"),1)
                self.assertEqual(result["pilot_revisions"]["gcm_mask"],1)
                self.assertTrue((stage/"pilot-revision-encryption.json").is_file())
                enc=stage/"encrypted"/(pilot.pilot_encryption_id(sku,version,digest)+".fluxenc")
                initial=enc.read_bytes()
                again=factory.encrypted_staging_preflight(staging)
                self.assertEqual(again["counts"].get("revision_verified_existing"),1)
                self.assertEqual(again["pilot_revisions"]["gcm_mask"],1)
                enc.write_bytes(initial[:-1]+bytes([initial[-1]^1]))
                tampered=enc.read_bytes()
                refused=factory.encrypted_staging_preflight(staging)
                self.assertEqual(refused["counts"].get("revision_deferred"),1)
                self.assertEqual(refused["pilot_revisions"]["gcm_mask"],0)
                self.assertEqual(refused["pilot_revisions"]["conditioned_mask"],1)
                self.assertEqual(enc.read_bytes(),tampered)
                self.assertEqual(source.read_bytes(),raw)
