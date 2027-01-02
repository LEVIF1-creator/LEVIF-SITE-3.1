import gzip,hashlib,json,sqlite3,tempfile,unittest
from contextlib import closing
from pathlib import Path
from esco_activity_filter import SKILL_TYPE
import titan_esco_evidence_registry as e
class RegistryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.p=Path(self.temp.name)
  self.counts={'occupations':33,'links':33,'unique_skills':1}
  p={'version':'v1.2.1','language':'fr','api_total':3658,'page_receipts':[{}]*37,'source_api':'https://ec.europa.eu/esco/api/resource/occupation'}
  # Synthetic schema fixture only, cannot be passed with the real release digest.
  self.rows=[{'schema':1,'provenance':p,'counts':self.counts}]
  for i in range(33):self.rows.append({'uri':f'http://data.europa.eu/esco/occupation/00000000-0000-0000-0000-{i:012x}','label':'Gestionnaire','description':'Documents internes','skills':[{'uri':'http://data.europa.eu/esco/skill/00000000-0000-0000-0000-000000000001','label':'classer des documents','type':SKILL_TYPE,'relation':'hasEssentialSkill'}]})
 def write(self,rows):
  f=self.p/'fixture.gz';f.write_bytes(gzip.compress(('\n'.join(json.dumps(x) for x in rows)+'\n').encode()));return f,hashlib.sha256(f.read_bytes()).hexdigest()
 def test_batch_resume_no_need_and_dedup_skills(self):
  f,h=self.write(self.rows)
  with closing(sqlite3.connect(self.p/'db.sqlite')) as db:m=e.sync(db,f,h,self.counts,999)
  self.assertEqual(m['processed'],32);self.assertEqual(m['candidate_skill_uris'],1)
  with closing(sqlite3.connect(self.p/'db.sqlite')) as db:
   m=e.sync(db,f,h,self.counts);self.assertEqual(m['processed'],33);self.assertTrue(m['complete']);self.assertEqual(m['unique_skill_uris'],1);self.assertEqual(m['designs_admitted'],0);self.assertEqual(m['products_manufactured'],0)
   self.assertEqual(e.sync(db,f,h,self.counts),m)
 def test_isco_groups_and_tamper_refused(self):
  f,h=self.write(self.rows)
  with closing(sqlite3.connect(':memory:')) as db:
   with self.assertRaises(ValueError):e.sync(db,f,'0'*64,self.counts)
   altered=list(self.rows);altered[1]=dict(altered[1],uri='http://data.europa.eu/esco/isco/C3339');g,t=self.write(altered)
   with self.assertRaises(ValueError):e.sync(db,g,t,self.counts)
   self.assertEqual(e.metrics(db,t)['processed'],0)
 def test_incomplete_receipts_refused(self):
  rows=list(self.rows);rows[0]=dict(rows[0],provenance=dict(rows[0]['provenance'],page_receipts=[]));f,h=self.write(rows)
  with closing(sqlite3.connect(':memory:')) as db:
   with self.assertRaises(ValueError):e.sync(db,f,h,self.counts)
if __name__=='__main__':unittest.main()
