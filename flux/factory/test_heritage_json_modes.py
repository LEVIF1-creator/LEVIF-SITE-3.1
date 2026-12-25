import io,json,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import factory,heritage_baseline as baseline,heritage_recovery as recovery,heritage_json_modes as modes,heritage_publication

SOURCE=b'''import json,sys
from pathlib import Path
def run(rows,mode):
    seen=set();total=0
    for r in rows:
        if r['id'] in seen:raise ValueError('duplicate')
        seen.add(r['id']);total+=r['reel']-r['prevu']
    return [{'groupe':'A','resultat':total}]
if __name__=='__main__':
    rows=json.loads(Path(sys.argv[1]).read_text());Path(sys.argv[2]).write_text(json.dumps(run(rows,'ecarts')))
'''
DATA=[{'id':'one','groupe':'A','prevu':3,'reel':7}]
def fixture():
    buff=io.BytesIO()
    with zipfile.ZipFile(buff,'w') as z:
        for n,b in {'app.py':SOURCE,'test_app.py':b"from app import run\nassert run([{'id':'a','reel':5,'prevu':3}],'ecarts')==[{'groupe':'A','resultat':2}]\n",'exemple.json':json.dumps(DATA).encode(),'README.md':b'Synthetic historical fixture'}.items():z.writestr(n,b)
    raw=buff.getvalue();ident='SYNTHETIC-JSON'
    profile={'archive_sha256':recovery.sha(raw),'source_sha256':recovery.sha(SOURCE),'mode':'ecarts','family':'group','sku':None,'oracle_input':DATA,'oracle_output':[{'groupe':'A','resultat':4}],'guard_required':True}
    return ident,raw,profile

class HeritageJsonTests(unittest.TestCase):
    def test_exact_profiles_and_private_registry(self):
        registry=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'));batch=recovery.batches(Path(recovery.__file__).with_name('heritage-register.json'),registry)[-1]
        self.assertEqual(len(modes.PROFILES),70);self.assertEqual(sum(p['guard_required'] for p in modes.PROFILES.values()),50)
        self.assertEqual(batch,(31,{k:p['archive_sha256'] for k,p in modes.PROFILES.items()}))
        self.assertFalse(set(modes.PROFILES)&set(baseline.PROFILES));self.assertFalse(set(modes.PROFILES)&set(heritage_publication.PROFILES))
    def test_original_exact_and_safe_launch_from_other_directory(self):
        ident,raw,p=fixture()
        with patch.object(modes,'PROFILES',{ident:p}):
            c=modes.build(raw,ident,factory.inspect_members,factory.privacy_gate);self.assertEqual(c,modes.build(raw,ident,factory.inspect_members,factory.privacy_gate))
            with zipfile.ZipFile(io.BytesIO(c)) as z:
                self.assertIn(b'from FLUX_JSON_GUARD import main',z.read('app.py'));self.assertEqual(z.read('app.py').split(b"\nif __name__")[0].strip(),SOURCE.split(b"\nif __name__")[0].strip());self.assertEqual(json.loads(z.read('FLUX-FILIATION.json'))['original_sha256'],recovery.sha(raw))
                self.assertNotIn('LICENSE.txt',z.namelist())
            proof=modes.qualify(c,ident,factory.inspect_members,factory.privacy_gate,baseline.GUARD)
            self.assertEqual(proof['checks'],8);self.assertEqual(proof['windows'],os.name=='nt');self.assertTrue(proof['prototype']);self.assertFalse(proof['payment_enabled'])
            with self.assertRaises(ValueError):modes.build(raw+b'changed',ident,factory.inspect_members,factory.privacy_gate)
            with patch.dict(p,{'source_sha256':'0'*64}),self.assertRaises(ValueError):modes.build(raw,ident,factory.inspect_members,factory.privacy_gate)
    @unittest.skipUnless(os.name=='nt','Windows private physical intake')
    def test_tick_persists_and_snapshot_rejects_tampering(self):
        ident,raw,p=fixture()
        with tempfile.TemporaryDirectory() as td,patch.object(modes,'PROFILES',{ident:p}):
            root=Path(td).resolve();stage=root/'heritage';state=root/'data';state.mkdir();(stage/'originals').mkdir(parents=True);src=stage/'originals'/(ident+'.zip');src.write_bytes(raw)
            approved={ident:p['archive_sha256']};self.assertTrue(modes.tick(state,stage,approved,factory.inspect_members,factory.privacy_gate,baseline.GUARD))
            snap=modes.snapshot(state,123,stage);self.assertEqual((snap['passed'],snap['expected'],snap['review']),(1,1,0));self.assertIsNone(modes.tick(state,stage,approved,factory.inspect_members,factory.privacy_gate,baseline.GUARD));self.assertEqual(src.read_bytes(),raw)
            dst=modes.candidate_path(stage,ident);dst.write_bytes(dst.read_bytes()+b'changed');self.assertEqual(modes.snapshot(state,123,stage)['passed'],0)

if __name__=='__main__':unittest.main()
