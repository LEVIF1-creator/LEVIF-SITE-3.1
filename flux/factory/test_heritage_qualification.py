import io,json,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import factory,heritage_qualification as h,heritage_recovery as r
APP=b'''import json,sys,zipfile
from pathlib import Path
p=Path(sys.argv[1]);out=Path(sys.argv[3]);data=json.loads(p.read_bytes())
if data!={'correct':True} or out.exists():sys.exit(2)
with out.open('xb') as f:
    with zipfile.ZipFile(f,'w') as z:z.writestr('Proof.json',json.dumps({'exact':'ok'}))
sys.exit(3)
'''
def zipdata(items):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for n,v in items.items():z.writestr(n,v)
 return b.getvalue()
def fixture():
 inner=zipdata({'TEST/app.py':APP,'TEST/test_app.py':b'assert True','TEST/README.txt':'synthetic acceptance fixture'});inner_sha=r.sha(inner)
 outer=zipdata({'FLUX-SYNTHETIC.zip':inner,'RECETTE-LINUX.json':json.dumps({'produit':'SYNTHETIC-V1','archive_sha256':inner_sha})});return outer,inner_sha

def workload(ident,root):
 p=root/'entree.json';p.write_text('{"correct": true}',encoding='utf8');return [p],{'exact':'ok'},1,1

class HeritageQualificationTests(unittest.TestCase):
 def test_no_private_source_in_ci_fixture_and_exact_launcher(self):
  raw,inner=fixture();profiles={'SYNTHETIC-V1':('app.py','Proof.json',('entree',),inner)}
  with patch.object(h,'PROFILES',profiles),patch.object(h,'workload',workload):
   data=h.upgraded(raw,'SYNTHETIC-V1',factory.inspect_members,factory.privacy_gate)
   self.assertEqual(data,h.upgraded(raw,'SYNTHETIC-V1',factory.inspect_members,factory.privacy_gate))
   with zipfile.ZipFile(io.BytesIO(data)) as z:
    self.assertEqual(z.read('app.py'),APP);lineage=json.loads(z.read('FLUX-FILIATION.json'));self.assertEqual(lineage['original_sha256'],r.sha(raw));self.assertEqual(lineage['inner_sha256'],inner);self.assertFalse(lineage['payment_enabled'])
   proof=h.qualify(data,'SYNTHETIC-V1',factory.inspect_members,factory.privacy_gate);self.assertEqual(proof['candidate_sha256'],r.sha(data));self.assertEqual(proof['checks'],6);self.assertEqual(proof['windows'],os.name=='nt')
   with patch.dict(h.PROFILES,{'SYNTHETIC-V1':('app.py','Proof.json',('entree',),'0'*64)}):
    with self.assertRaises(ValueError):h.upgraded(raw,'SYNTHETIC-V1',factory.inspect_members,factory.privacy_gate)
 def test_exact_retours_migration_preserves_sources_and_flushes(self):
  source=b"with tmp.open('rb') as f:\n    os.fsync(f.fileno())\n"
  files={'retours.py':source,'test_retours.py':b'assert True'}
  with self.assertRaises(ValueError):h.corrected_members('RETOURS-RAPPROCHER-V1',files)
  with patch.object(h,'RETOURS_SOURCE_SHA',r.sha(source)):
   fixed=h.corrected_members('RETOURS-RAPPROCHER-V1',files)
   self.assertEqual(fixed['retours.py'],source.replace(b"'rb'",b"'r+b'"))
   self.assertEqual(fixed['test_retours.py'],files['test_retours.py'])
   self.assertEqual(files['retours.py'],source)
   self.assertEqual(h.package_revision('RETOURS-RAPPROCHER-V1'),'rev3')
   self.assertEqual(h.package_revision('DEVIS-LIGNES-V1'),'rev2')
   with tempfile.TemporaryDirectory() as td:
    tmp=Path(td)/'report.zip'
    tmp.write_bytes(b'fixture')
    exec(compile(fixed['retours.py'],'<synthetic>','exec'),{'tmp':tmp,'os':os})
    self.assertEqual(tmp.read_bytes(),b'fixture')
 def test_status_payload_survives_no_recipient_key(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'heritage-recovery-status.json';p.write_text(json.dumps({'last_attempt':100,'received':3,'expected':107,'status':'waiting','error':'ValueError'}))
   result=r.intake_snapshot(Path(td),105);self.assertEqual(result['received'],3);self.assertEqual(result['expected'],107);self.assertEqual(result['error'],'ValueError')
 @unittest.skipUnless(os.name=='nt','physical Windows filesystem path handling')
 def test_windows_private_candidate_no_clobber(self):
  raw,inner=fixture();ident='SYNTHETIC-V1';profiles={ident:('app.py','Proof.json',('entree',),inner)}
  with tempfile.TemporaryDirectory() as td:
   root=Path(td).resolve();state=root/'data';state.mkdir();stage=root/'private'/'heritage-recovery';orig=stage/'originals';orig.mkdir(parents=True);src=orig/(ident+'.zip');src.write_bytes(raw)
   with patch.object(h,'PROFILES',profiles),patch.object(h,'workload',workload),patch.object(r,'registry',return_value={ident:r.sha(raw)}),patch.object(h.control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(h.control,'resource_snapshot',return_value={'available_memory_bytes':4*h.control.GIB,'disk_free_bytes':4*h.control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
    h.tick(state,root,h.control.defaults(),factory.inspect_members,factory.privacy_gate);receipt=h.read_status(state)[ident];self.assertEqual(receipt['status'],'technical_passed');self.assertTrue(receipt['windows']);dst=stage/'qualified'/(ident+'-rev2.zip');self.assertEqual(r.sha(dst.read_bytes()),receipt['candidate_sha256']);self.assertEqual(src.read_bytes(),raw)
    proof=h.snapshot(state,receipt['updated_at']);self.assertEqual(proof['qualified'],1);self.assertEqual(proof['receipt'][2],receipt['candidate_sha256'])
    dst.write_bytes(b'changed');self.assertIsNone(h.snapshot(state,receipt['updated_at']));h.tick(state,root,h.control.defaults(),factory.inspect_members,factory.privacy_gate);self.assertEqual(dst.read_bytes(),b'changed');self.assertEqual(h.read_status(state)[ident]['status'],'deferred')

if __name__=='__main__':unittest.main()
