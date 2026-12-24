import io,json,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import factory,heritage_baseline as b,heritage_recovery as r

APP=b'''import json,sys,zipfile
from pathlib import Path
try:
    p=Path(sys.argv[1]);out=Path(sys.argv[3]);data=json.loads(p.read_bytes())
    if data!={'correct':True} or out.exists():raise ValueError()
    with out.open('xb') as f:
        with zipfile.ZipFile(f,'w') as z:z.writestr('Proof.json',json.dumps({'exact':'ok'}))
except (OSError,ValueError,TypeError):sys.exit(2)
sys.exit(3)
'''
TEST=b'''import unittest,json
from pathlib import Path
class Tests(unittest.TestCase):
    def test_exact_input(self):self.assertEqual(json.loads(Path('exemple.json').read_text()),{'correct':True})
'''
def pack(items):
    o=io.BytesIO()
    with zipfile.ZipFile(o,'w') as z:
        for n,v in items.items():z.writestr(n,v)
    return o.getvalue()

def fixture():
    prefix='TEST/'
    ident='SYNTHETIC-V1';inner=pack({prefix+'app.py':APP,prefix+'test_app.py':TEST,prefix+'exemple.json':b'{"correct":true}',prefix+'README.txt':'Synthetic fixture'})
    prof={'app':'app.py','fixture':'exemple.json','report_members':['Proof.json'],'tests':1,'inner_sha256':r.sha(inner)}
    receipt={'produit':ident,'archive_sha256':r.sha(inner),'commande':['app.py','exemple.json','--sortie'],'sorties':['Proof.json'],'tests':1,'refuses_ecrasement':True}
    outer=pack({'synthetic.zip':inner,'RECETTE-LINUX.json':json.dumps(receipt)})
    return ident,outer,prof

class BaselineTests(unittest.TestCase):
    def test_exact_origin_and_replay(self):
        ident,raw,prof=fixture()
        with patch.object(b,'PROFILES',{ident:prof}):
            candidate=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
            self.assertEqual(candidate,b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate))
            result=b.qualify(candidate,ident,factory.inspect_members,factory.privacy_gate)
            self.assertEqual(result['tests_run'],1);self.assertEqual(result['checks'],5)
            self.assertTrue(result['baseline_only']);self.assertFalse(result['payment_enabled'])
            self.assertEqual(result['windows'],os.name=='nt')
            with zipfile.ZipFile(io.BytesIO(candidate)) as z:
                self.assertEqual(z.read('app.py'),APP)
                self.assertEqual(json.loads(z.read('FLUX-FILIATION.json'))['original_sha256'],r.sha(raw))
            with self.assertRaises(ValueError):b.build(raw,ident,'0'*64,factory.inspect_members,factory.privacy_gate)
    def test_refuses_bad_receipt(self):
        ident,raw,prof=fixture()
        with patch.object(b,'PROFILES',{ident:{**prof,'tests':2}}):
            with self.assertRaises(ValueError):b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
    def test_refuses_missing_test(self):
        ident,raw,prof=fixture()
        with patch.object(b,'PROFILES',{ident:prof}):
            candidate=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
        with patch.object(b,'PROFILES',{ident:{**prof,'tests':2}}):
            with self.assertRaises(ValueError):b.qualify(candidate,ident,factory.inspect_members,factory.privacy_gate)
    @unittest.skipUnless(os.name=='nt','Windows private verification')
    def test_private_stage_no_clobber(self):
        import factory_control as control
        ident,raw,prof=fixture()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();state=root/'data';state.mkdir();stage=root/'private'/'heritage-recovery';orig=stage/'originals';orig.mkdir(parents=True);src=orig/(ident+'.zip');src.write_bytes(raw)
            with patch.object(b,'PROFILES',{ident:prof}),patch.object(r,'registry',return_value={ident:r.sha(raw)}),patch.object(control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(control,'resource_snapshot',return_value={'available_memory_bytes':4*control.GIB,'disk_free_bytes':4*control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                b.tick(state,root,control.defaults(),factory.inspect_members,factory.privacy_gate)
                result=b.read_status(state)[ident];self.assertEqual(result['status'],'baseline_passed')
                dst=stage/'baseline'/(ident+'-baseline1.zip')
                self.assertEqual(r.sha(dst.read_bytes()),result['candidate_sha256']);self.assertEqual(src.read_bytes(),raw)
                self.assertEqual(b.snapshot(state,result['updated_at'])['passed'],1)
                dst.write_bytes(b'changed')
                self.assertEqual(b.snapshot(state,result['updated_at'])['passed'],0)
                b.tick(state,root,control.defaults(),factory.inspect_members,factory.privacy_gate)
                self.assertEqual(dst.read_bytes(),b'changed');self.assertEqual(b.read_status(state)[ident]['status'],'review_required')
