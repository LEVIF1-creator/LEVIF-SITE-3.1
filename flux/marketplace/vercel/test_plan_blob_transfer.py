import hashlib,json,tempfile,unittest,zipfile
from pathlib import Path
from plan_blob_transfer import plan
class PlanBlob(unittest.TestCase):
    def test_exact_factory_manifest_and_explicit_approval(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();objects=root/"commerce-staging"/"objects";objects.mkdir(parents=True)
            tmp=objects/"tmp.zip"
            with zipfile.ZipFile(tmp,"w") as z:z.writestr("README.txt","fixture")
            sha=hashlib.sha256(tmp.read_bytes()).hexdigest();p=objects/(sha+".zip");tmp.rename(p)
            sku="FLUX-PY-FIXTURE-001"
            item=dict(sku=sku,sha256=sha,object_key="objects/"+sha+".zip",status="staged_exact_zip",sale_enabled=False,commercial_review_required=True)
            manifest=root/"delivery-staging.json"
            manifest.write_text(json.dumps(dict(schema=1,items=[item],commercial_release=False,payment_activation=False)))
            self.assertEqual(plan(root)["counts"],{"awaiting_transfer_approval":1})
            approval=root/"blob-transfer-approvals.json"
            approval.write_text(json.dumps(dict(schema=1,items=[dict(sku=sku,sha256=sha,cloud_transfer_authorized=True,privacy_review=True,ip_disclosure_review=True)])))
            self.assertEqual(plan(root)["counts"],{"ready":1})
            p.write_bytes(b"changed")
            self.assertEqual(plan(root)["counts"],{"invalid_archive":1})
            item["object_key"]="../escape.zip"
            manifest.write_text(json.dumps(dict(schema=1,items=[item],commercial_release=False,payment_activation=False)))
            with self.assertRaises(ValueError):plan(root)
    def test_snapshot_next_to_objects_is_authoritative(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            objects=root/"commerce-staging"/"objects"
            objects.mkdir(parents=True)
            sku="FLUX-PY-FIXTURE-001"
            item=dict(sku=sku,sha256="a"*64,object_key="objects/"+"a"*64+".zip",status="staged_exact_zip",sale_enabled=False,commercial_review_required=True)
            report=dict(schema=1,items=[item],commercial_release=False,payment_activation=False)
            (root/"delivery-staging.json").write_text(json.dumps(dict(report,items=[])),encoding="utf8")
            snapshot=objects.parent/"delivery-staging.json"
            snapshot.write_text(json.dumps(report),encoding="utf8")
            self.assertEqual(plan(root)["counts"],{"awaiting_transfer_approval":1})
            snapshot.write_text(json.dumps(dict(report,payment_activation=True)),encoding="utf8")
            with self.assertRaises(ValueError):plan(root)
if __name__=="__main__":unittest.main()
