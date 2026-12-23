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
