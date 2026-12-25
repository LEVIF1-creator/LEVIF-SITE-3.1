import io,json,logging,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import factory,heritage_core_revision as revised,heritage_core as core,heritage_recovery as recovery

SOURCE=b'''import logging,os
from pathlib import Path

def get_logger(name: str, logfile: str | os.PathLike | None = None, verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    if logfile:
        fh = logging.FileHandler(logfile, encoding="utf-8")
        logger.addHandler(fh)
    return logger
'''

class RevisionTests(unittest.TestCase):
    def test_shared_logger_open_handle_removed_preserves_records(self):
        old={};new={}
        with patch.object(revised,'COMMON_SHA',recovery.sha(SOURCE)):
            exec(SOURCE,old);exec(revised.patch_common(SOURCE),new)
            with self.assertRaisesRegex(ValueError,'source integrity'):revised.patch_common(SOURCE+b'\n')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/'before.log';b=root/'after.log'
            logger=old['get_logger']('flux-core-test-before',a);logger.info('one')
            fh=logger.handlers[0]
            self.assertIsNotNone(fh.stream);self.assertFalse(fh.stream.closed)
            if os.name=='nt':
                with self.assertRaises(PermissionError):a.unlink()
            logger.removeHandler(fh);fh.close()
            logger=new['get_logger']('flux-core-test-after',b);logger.info('one');logger.info('two');fh=logger.handlers[0]
            self.assertIsNone(fh.stream);self.assertEqual(b.read_text(),'one\ntwo\n')
            b.unlink();logger.info('three');self.assertEqual(b.read_text(),'three\n');self.assertIsNone(fh.stream);b.unlink()
            logger.removeHandler(fh);fh.close()

    def test_candidate_exact_lineage_no_changes_to_original_tests_or_guides(self):
        members={'PRODUIT.txt':b'synthetic','COMMENCER-ICI.md':b'Fixture guide','DEMO-WINDOWS.bat':b'@echo off',
                 'demo_pro.py':b'import json; print(json.dumps({"synthetic":[{"code":0}]}))',
                 'produit/flux_common.py':SOURCE,'produit/tests/test_x.py':b'import unittest\nclass Test(unittest.TestCase):\n def test_value(self):self.assertEqual(1,1)\n'}
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:
            for k,v in members.items():z.writestr(k,v)
        raw=out.getvalue();expected=recovery.sha(raw);ident='CORE-SYNTHETIC';profile={'id':'synthetic','tests':1,'demo_commands':1,'suite':'produit','prototype':False}
        with patch.object(revised,'CORE_IDS',{ident}),patch.object(revised,'COMMON_SHA',recovery.sha(SOURCE)),patch.dict(core.PROFILES,{ident:profile}):
            data,proof=revised.qualify(raw,ident,expected,factory.inspect_members,factory.privacy_gate)
            self.assertEqual(revised.build(raw,ident,expected,factory.inspect_members,factory.privacy_gate),data)
            self.assertEqual(proof['candidate_sha256'],recovery.sha(data));self.assertEqual(proof['original_sha256'],expected);self.assertFalse(proof['payment_enabled'])
            self.assertEqual((proof['tests_run'],proof['commands_run'],proof['checks']),(1,1,5))
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for n,b in members.items():
                    if n.endswith('/flux_common.py'):self.assertNotEqual(z.read(n),b)
                    else:self.assertEqual(z.read(n),b)
                self.assertEqual(json.loads(z.read('FLUX-ORIGINE-REVISION.json'))['original_sha256'],expected)
            with self.assertRaisesRegex(ValueError,'original SHA mismatch'):revised.build(raw,ident,'0'*64,factory.inspect_members,factory.privacy_gate)
        self.assertEqual(recovery.sha(raw),expected)

    def test_revision_rechecks_once_without_weakening_original_gate(self):
        import heritage_failure as failure
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);stage=root/'private';original=stage/'originals';original.mkdir(parents=True)
            ident='CORE-TEST';raw=b'original bytes';source=original/(ident+'.zip');source.write_bytes(raw)
            rows={ident:{'status':'review_required','reason':'original_tests_failed','updated_at':100}}
            def save(path,data):rows.update(data['products'])
            with patch.object(revised,'CORE_IDS',{ident}),patch.object(revised,'records',return_value=rows),patch.object(revised.keys,'private_path',side_effect=lambda p:p),patch.object(revised.keys,'bounded',side_effect=lambda p,size:p.read_bytes()),patch.object(revised.control,'atomic_json',side_effect=save),patch.object(revised.time,'time',return_value=1000),patch.object(revised,'qualify',side_effect=failure.QualificationFailure('original_tests_failed','WinError1314','test_safe')) as qualify:
                self.assertTrue(revised.tick(root,stage,{ident:recovery.sha(raw)},{},None,None))
                self.assertEqual(rows[ident]['status'],'review_required')
                self.assertEqual(rows[ident]['diagnostic_revision'],2)
                self.assertEqual(rows[ident]['diagnostic_rechecked_at'],1000)
                self.assertEqual(rows[ident]['exception_kind'],'WinError1314')
                self.assertFalse(revised.tick(root,stage,{ident:recovery.sha(raw)},{},None,None))
                qualify.assert_called_once()
            self.assertEqual(source.read_bytes(),raw)

if __name__=='__main__':unittest.main()
