import os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import heritage_failure as f
import heritage_baseline as b
import heritage_extended as e
import metier_deep as md

class ReviewDiagnostics(unittest.TestCase):
    def test_exact_errors_only(self):
        self.assertEqual(f.reason(ValueError('original tests not all passed')),'original_tests_failed')
        self.assertEqual(f.reason(ValueError('demo failed')),'demo_exit_failed')
        self.assertEqual(f.reason(ValueError('report saved at D:/private/customer.csv')),'other_validation')
        self.assertEqual(f.reason(OSError('D:/secret/key')),'io_error')
        self.assertEqual(f.reason(subprocess.TimeoutExpired('private command',90)),'timeout')
    def test_rate_limit_and_known_reason(self):
        records={'A':{'status':'review_required','updated_at':100},'B':{'status':'review_required','updated_at':101},'C':{'status':'review_required','updated_at':40,'reason':'demo_exit_failed'},'D':{'status':'review_required','updated_at':1}}
        self.assertEqual(f.diagnostic_candidate(records,['A','B','C'],1001),'A')
        records['A'].update(status='baseline_passed',diagnostic_rechecked_at=1001)
        self.assertIsNone(f.diagnostic_candidate(records,['A','B','C'],1900))
        self.assertEqual(f.diagnostic_candidate(records,['A','B','C'],1901),'B')
    def test_no_private_details(self):
        b_id=next(iter(b.PROFILES));c_id=next(iter(e.core.PROFILES))
        with tempfile.TemporaryDirectory() as d:
            with patch.object(b,'read_status',return_value={b_id:{'status':'review_required','reason':'launcher_failed','error':'secret'},'INJECTED':{'status':'review_required','reason':'launcher_failed'}}),patch.object(e,'read_status',return_value={c_id:{'status':'review_required','reason':'D:/secret','error':'secret'}}):
                s=f.snapshot(Path(d),900)
            self.assertEqual(s,{'v':1,'kind':'heritage_failure_diagnostics','t':900,'known':1,'unknown':1,'receipt':['baseline',b_id,'launcher_failed',None,None]})

    def test_only_exact_test_name_from_source(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'test_safe.py').write_text('def test_valid_case(): pass')
            error=f.test_failure('original_tests_failed','FAIL: test_valid_case (module.Class.test_valid_case)\nPermissionError: D:/private/customer.csv',root)
            self.assertEqual(f.reason(error),'original_tests_failed')
            self.assertEqual(f.detail(error),{'exception_kind':'PermissionError','test_id':'test_valid_case'})
            error=f.test_failure('original_tests_failed','FAIL: test_not_in_source (module.Class.test_not_in_source)\nTypeError: hidden',root)
            self.assertEqual(f.detail(error),{'exception_kind':'TypeError'})

    def test_native_exception_kind_visible_only_if_allowlisted(self):
        b_id=next(iter(b.PROFILES))
        with tempfile.TemporaryDirectory() as d:
            with patch.object(b,'read_status',return_value={b_id:{'status':'review_required','reason':'io_error','error':'PermissionError'}}),patch.object(e,'read_status',return_value={}):
                s=f.snapshot(Path(d),900)
            self.assertEqual(s['receipt'],['baseline',b_id,'io_error','PermissionError',None])

    def test_exact_metier_failure_and_no_raw_data(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.object(b,'read_status',return_value={}),patch.object(e,'read_status',return_value={}),patch.object(md,'records',return_value={'accueil':{'status':'review_required','reason':'report_difference','error':'ValueError'},'unknown':{'status':'review_required','reason':'source_changed','error':'secret'}}):
                s=f.snapshot(Path(d),900)
            self.assertEqual(s['receipt'],['metier','accueil','report_difference','ValueError',None])
            self.assertEqual((s['known'],s['unknown']),(1,0))
        self.assertEqual(f.reason(ValueError('independent report mismatch')),'report_difference')
        self.assertEqual(f.reason(ValueError('secret file location')),'other_validation')
