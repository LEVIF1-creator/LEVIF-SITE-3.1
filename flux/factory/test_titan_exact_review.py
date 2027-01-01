import hashlib,json,sqlite3,unittest
from unittest.mock import patch
import titan_discovery as discovery
import titan_innovation as innovation
import titan_local_design as design

class ExactReviewTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close)
        discovery.register_autonomous_needs(self.db);innovation.init(self.db)
        # Initialize the normal planner/review schema without admitting a model call.
        design.run(self.db,limit=1,review_enabled=True,should_continue=lambda:False)
        self.need=discovery.AUTONOMOUS_RESEARCHED_NEEDS[2]
        job,title,benefit,kind=self.need
        self.key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
        self.spec={'kind':kind};self.context={'occupation':job,'title':title,'benefit':benefit}
    def stage_reject(self,key=None,spec=None,context=None,reason='need_mismatch'):
        key=key or self.key;spec=spec or self.spec;context=context or self.context
        self.assertTrue(design.stage_review(self.db,key,spec,[],context))
        with self.db:
            self.db.execute("UPDATE ecc_design_reviews SET status='reject',reason=?,attempts=1,retry_after=17,reviewer_model='qwen3:4b' WHERE need_id=?",(reason,key))
            self.db.execute("INSERT INTO local_design_attempts VALUES(?,'rejected',1,27,12)",(key,))
    def test_exact_gate_binds_identity_text_revision_and_kind(self):
        self.assertTrue(design.exact_registered_review(self.db,self.key,self.spec,self.context))
        self.assertFalse(design.exact_registered_review(self.db,self.key,self.spec,dict(self.context,benefit='Wrong operation')))
        self.assertFalse(design.exact_registered_review(self.db,self.key,{'kind':'sequence_gap'},self.context))
        self.assertFalse(design.exact_registered_review(self.db,'wrong',self.spec,self.context))
        with self.db:self.db.execute("UPDATE discovery_needs SET source_revision='wrong' WHERE id=?",(self.key,))
        self.assertFalse(design.exact_registered_review(self.db,self.key,self.spec,self.context))
    def test_recheck_once_preserves_prior_and_never_approves(self):
        self.stage_reject()
        raw=self.db.execute("SELECT contract,context,trace,role_revision FROM ecc_design_reviews WHERE need_id=?",(self.key,)).fetchone()
        self.assertEqual(design.reopen_exact_review_mismatch(self.db),1)
        self.assertEqual(self.db.execute("SELECT prior_status,prior_reason,prior_attempts,prior_retry_after,prior_model,prior_local_status,prior_local_attempts,prior_local_retry_after,prior_local_revision FROM ecc_exact_review_rechecks").fetchone(),('reject','need_mismatch',1,17.0,'qwen3:4b','rejected',1,27.0,12))
        self.assertEqual(self.db.execute("SELECT contract,context,trace,role_revision FROM ecc_design_reviews WHERE need_id=?",(self.key,)).fetchone(),raw)
        self.assertEqual(self.db.execute("SELECT status FROM ecc_design_reviews").fetchone()[0],'pending')
        self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
        with self.db:
            self.db.execute("UPDATE ecc_design_reviews SET status='reject',reason='need_mismatch'")
            self.db.execute("UPDATE local_design_attempts SET status='rejected'")
        self.assertEqual(design.reopen_exact_review_mismatch(self.db),0)
    def test_wrong_reason_or_already_approved_artifact_never_rechecked(self):
        self.stage_reject(reason='missing_inputs')
        self.assertEqual(design.reopen_exact_review_mismatch(self.db),0)
        with self.db:self.db.execute("UPDATE ecc_design_reviews SET reason='need_mismatch'")
        contract=innovation.intake(self.db,dict(self.spec,evidence='existing audit fixture'))
        with self.db:self.db.execute("UPDATE innovation_needs SET status='design_approved' WHERE id=?",(contract,))
        self.assertEqual(design.reopen_exact_review_mismatch(self.db),0)
    def test_exact_uses_new_prompt_and_general_stays_old(self):
        self.assertTrue(design.stage_review(self.db,self.key,self.spec,[],self.context))
        import urllib.request
        requests=[];original=urllib.request.Request
        def capture(*args,**kwargs):
            req=original(*args,**kwargs);requests.append(json.loads(req.data));return req
        with patch.object(design.urllib.request,'Request',side_effect=capture):
            design.review_pending(self.db,1,'qwen3:4b',lambda:True,before_request=lambda:False)
        self.assertEqual(len(requests),1);self.assertTrue(requests[0]['prompt'].startswith(design.EXACT_REVIEW_GUIDANCE))
        self.assertIn('Rows of kind bound',requests[0]['prompt'])
        # Unregistered formula review is not eligible for the new language policy.
        with self.db:self.db.execute("UPDATE ecc_design_reviews SET status='reject'")
        self.assertTrue(design.stage_review(self.db,'generic',{'kind':'formula','expression':['a','b','sub','0','max']},[],{'title':'Stock','benefit':'Calcul du stock restant','occupation':'A'}))
        requests.clear()
        with patch.object(design.urllib.request,'Request',side_effect=capture):
            design.review_pending(self.db,1,'qwen3:4b',lambda:True,before_request=lambda:False)
        self.assertEqual(len(requests),1);self.assertTrue(requests[0]['prompt'].startswith(design.REVIEWER_ROLE))

if __name__=='__main__':unittest.main()
