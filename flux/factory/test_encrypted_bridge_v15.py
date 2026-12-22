import hashlib,json,os,shutil,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import factory

@unittest.skipUnless(shutil.which("node"),"Node required for encryption bridge")
class EncryptedBridgeTests(unittest.TestCase):
    def test_exact_resume_and_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            (root/"objects").mkdir()
            source=root/"temp.zip"
            with zipfile.ZipFile(source,"w") as archive:archive.writestr("README.md","synthetic test")
            digest=hashlib.sha256(source.read_bytes()).hexdigest()
            obj=root/"objects"/(digest+".zip")
            source.rename(obj)
            sku="FLUX-TEST-1"
            staging={"transfer_manifest_status":"ready","local_staging_root":str(root),"items":[{"sku":sku,"sha256":digest,"status":"staged_exact_zip"}]}
            with patch.dict(os.environ,{"FLUX_ENCRYPTED_STAGING_ENABLED":"true","FLUX_ARCHIVE_MASTER_HEX":"a"*64}):
                initial=factory.encrypted_staging_preflight(staging)
                self.assertEqual(initial["counts"],{"encrypted":1})
                ident=hashlib.sha256(json.dumps([sku,"v1",digest],separators=(",",":")).encode()).hexdigest()
                enc=root/"encrypted"/(ident+".fluxenc")
                receipt=root/"encrypted"/(ident+".json")
                original=enc.read_bytes()
                raw=receipt.read_bytes()
                self.assertFalse(json.loads(raw)["paymentEnabled"])
                self.assertEqual(factory.encrypted_staging_preflight(staging)["counts"],{"verified_existing":1})
                self.assertEqual(enc.read_bytes(),original)
                # Interrupted after installing the encrypted object.
                receipt.unlink()
                self.assertEqual(factory.encrypted_staging_preflight(staging)["counts"],{"encrypted":1})
                self.assertEqual(enc.read_bytes(),original)
                self.assertEqual(receipt.read_bytes(),raw)
                # Tampered object must not be overwritten or accepted.
                enc.write_bytes(original[:-1]+bytes([original[-1]^1]))
                tampered=enc.read_bytes()
                self.assertEqual(factory.encrypted_staging_preflight(staging)["counts"],{"deferred":1})
                self.assertEqual(enc.read_bytes(),tampered)
                self.assertEqual(receipt.read_bytes(),raw)
                # Lost object with surviving receipt fails closed.
                enc.unlink()
                self.assertEqual(factory.encrypted_staging_preflight(staging)["counts"],{"deferred":1})
                self.assertFalse(enc.exists())
                self.assertEqual(receipt.read_bytes(),raw)
    def test_large_archive_through_factory_bridge(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            (root/"objects").mkdir()
            source=root/"temp.zip"
            with zipfile.ZipFile(source,"w",compression=zipfile.ZIP_STORED) as archive:
                archive.writestr("fixture.bin",b"x"*(5*1024*1024))
            digest=hashlib.sha256(source.read_bytes()).hexdigest()
            obj=root/"objects"/(digest+".zip")
            source.rename(obj)
            sku="FLUX-TEST-LARGE"
            staging={"transfer_manifest_status":"ready","local_staging_root":str(root),"items":[{"sku":sku,"sha256":digest,"status":"staged_exact_zip"}]}
            with patch.dict(os.environ,{"FLUX_ENCRYPTED_STAGING_ENABLED":"true","FLUX_ARCHIVE_MASTER_HEX":"a"*64}):
                self.assertEqual(factory.encrypted_staging_preflight(staging)["counts"],{"encrypted":1})
                ident=hashlib.sha256(json.dumps([sku,"v1",digest],separators=(",",":")).encode()).hexdigest()
                enc=root/"encrypted"/(ident+".fluxenc")
                receipt=json.loads((root/"encrypted"/(ident+".json")).read_text())
                self.assertEqual(receipt["bytes"],obj.stat().st_size+36)
                self.assertEqual(receipt["sha256"],digest)
                self.assertEqual(receipt["encryptedSha256"],hashlib.sha256(enc.read_bytes()).hexdigest())
                self.assertFalse(receipt["paymentEnabled"])
                self.assertEqual(factory.encrypted_staging_preflight(staging)["counts"],{"verified_existing":1})
                self.assertEqual(list((root/"archive-tmp").iterdir()),[])
    def test_disabled_and_missing_key(self):
        with patch.dict(os.environ,{"FLUX_ENCRYPTED_STAGING_ENABLED":"false"},clear=False):
            self.assertEqual(factory.encrypted_staging_preflight({})["status"],"disabled")
        with patch.dict(os.environ,{"FLUX_ENCRYPTED_STAGING_ENABLED":"true","FLUX_ARCHIVE_MASTER_HEX":""}):
            self.assertEqual(factory.encrypted_staging_preflight({"transfer_manifest_status":"ready"})["status"],"awaiting_master_key")
