import os,tempfile,unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
import heritage_publication as pub
class PublicationTests(unittest.TestCase):
 def test_only_exact_verified_deep_receipt(self):
  with tempfile.TemporaryDirectory(dir="/tmp" if os.name!="nt" else None) as d:
   root=Path(d).resolve();stage=root/'private'/'heritage-recovery';orig=stage/'originals';qualified=stage/'qualified';orig.mkdir(parents=True);qualified.mkdir()
   id='DEVIS-LIGNES-V1';src=orig/(id+'.zip');dst=qualified/(id+'-rev2.zip');src.write_bytes(b'original synthetic');dst.write_bytes(b'candidate synthetic');origsha=pub.recovery.sha(src.read_bytes());sha=pub.recovery.sha(dst.read_bytes())
   record={'status':'technical_passed','windows':True,'checks':6,'payment_enabled':False,'input_rows':5000,'output_rows':3000,'alert_rows':2000,'runtime_ms':343,'original_sha256':origsha,'candidate_sha256':sha}
   # Linux test harness /tmp includes a sandbox .git marker; mock only that path guard there.
   guard=nullcontext() if os.name=='nt' else patch.object(pub.keys,'private_path',side_effect=lambda p:Path(p).resolve())
   with guard,patch.object(pub.control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(pub.recovery,'registry',return_value={id:origsha}),patch.object(pub.deep,'read_status',return_value={id:record}),patch.object(pub.extended,'read_status',return_value={}):
    result=pub.collect(root,root)
    self.assertEqual(len(result),1);self.assertEqual(result[0]['sku'],'FLUX-DEVIS-LIGNES-V1');self.assertEqual(result[0]['sha256'],sha);self.assertFalse(result[0]['payment_enabled']);self.assertEqual(result[0]['technical_evidence']['input_rows'],5000)
    record['windows']=False;self.assertEqual(pub.collect(root,root),[]);record['windows']=True
    dst.write_bytes(b'changed');self.assertEqual(pub.collect(root,root),[])
    self.assertEqual(src.read_bytes(),b'original synthetic')
 def test_attach_preserves_existing_sku_and_sale(self):
  old={'sku':'X','sha256':'a'*64,'payment_enabled':False,'status':'fixture_tested','title':'original'}
  new={**old,'title':'new title','technical_evidence':{'kind':'independent_windows_fixture'}}
  self.assertEqual(pub.attach([old],[new])[0],{**old,'technical_evidence':new['technical_evidence']})
  self.assertEqual(pub.attach([old],[{**new,'sha256':'b'*64}]),[old])
  live={**old,'payment_enabled':True};self.assertEqual(pub.attach([live],[new]),[live])
if __name__=='__main__':unittest.main()
