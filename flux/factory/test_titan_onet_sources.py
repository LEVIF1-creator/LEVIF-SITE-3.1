"""Bounded official English source proofs, existing planner/reviewer remains mandatory."""
import json,sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import titan_onet_evidence_registry as registry
import titan_onet_admission as onet
import titan_profession_evidence as p
import titan_esco_admission as esco
import titan_esco_evidence_registry as ereg
import titan_discovery as discovery
import titan_local_design as design
import titan_innovation as i
import onet_activity_filter as scope
ROOT=Path(__file__).resolve().parents[2]
class Response:
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def read(self,*args):return json.dumps({'done':True,'done_reason':'stop','response':json.dumps({'kind':'no_fit','gap':'missing_data_contract'})}).encode()
class OnetStudy(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.seed=sqlite3.connect(':memory:')
  for _ in range(32):
   x=registry.sync_next(cls.seed,ROOT,32)
   if x['cursor']['occupations'][1]:break
  assert x['occupation_codes']==1016 and x['candidate_tasks_for_study']==90
  assert x['data_level_occupations']==923 and x['tasks_total']==18838
  for _ in range(10):
   z=ereg.sync(cls.seed,esco.SOURCE_PATH,esco.SOURCE_SHA,esco.SOURCE_COUNTS,limit=32)
   if z['candidate_skill_uris']>5:break
  p.sync(cls.seed,ROOT,limit=32)
 @classmethod
 def tearDownClass(cls):cls.seed.close()
 def setUp(self):
  self.db=sqlite3.connect(':memory:');self.seed.backup(self.db);i.init(self.db);design.ensure_attempt_tables(self.db)
  self.db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)');self.db.commit()
 def tearDown(self):self.db.close()
 def test_actual_safe_source_context_and_no_admission_by_import(self):
  self.assertEqual(self.db.execute('SELECT count(*) FROM discovery_needs').fetchone()[0],0)
  self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
  self.assertEqual(registry.metrics(self.db)['alias_links'],0)
  a=onet.queued_candidate(self.db);self.assertEqual(a[3],'onet_official');ctx=onet.source_context(self.db,a[0]);self.assertEqual(ctx['activity_evidence']['definition'],a[2]);self.assertTrue(a[4].startswith(onet.PREFIX));self.assertEqual(ctx['activity_evidence']['language'],'en');self.assertFalse(ctx['activity_evidence']['market_demand_verified'])
  self.assertEqual(onet.queued_candidate(self.db),a)
  self.assertEqual(discovery.route_contracts(self.db)['processed'],0)
 def test_real_rotation_and_single_request(self):
  a=p.queued_candidate(self.db);self.assertEqual(a[3],'rome_official');p.mark_attempt(self.db,a[0])
  b=p.queued_candidate(self.db);self.assertEqual(b[3],'esco_official');p.mark_attempt(self.db,b[0])
  c=p.queued_candidate(self.db);self.assertEqual(c[3],'onet_official');self.assertTrue(p.is_official(self.db,c[0]));self.assertEqual(p.queued_candidate(self.db),c)
  before=p.onet_due(self.db)
  with patch.object(design.urllib.request,'urlopen') as remote:
   x=design.propose(self.db,limit=1,review_enabled=True,before_request=lambda:False);remote.assert_not_called()
  self.assertEqual(x['status'],'resource_deferred');self.assertTrue(before and p.onet_due(self.db))
  with patch.object(design.urllib.request,'urlopen',return_value=Response()) as remote:
   x=design.propose(self.db,limit=1,review_enabled=True);self.assertEqual(remote.call_count,1)
   prompt=json.loads(remote.call_args.args[0].data)['prompt'];self.assertIn('Le texte O*NET décrit une activité professionnelle',prompt);self.assertIn('task_id',prompt)
  self.assertEqual(x['proposal_no_fit'],1);self.assertFalse(p.onet_due(self.db));self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
  self.assertEqual(p.queued_candidate(self.db)[3],'rome_official')
 def test_tamper_and_missing_marker_fail_closed(self):
  row=onet.queued_candidate(self.db);self.assertIsNotNone(p.source_context(self.db,row[0]));self.db.execute('UPDATE onet_safe_tasks SET text=? WHERE task_id=(SELECT task_id FROM onet_activity_design WHERE need_id=?)',('invented',row[0]));self.db.commit();self.assertIsNone(p.source_context(self.db,row[0]));self.assertEqual(discovery.route_contracts(self.db)['processed'],0)
  self.db.execute('DELETE FROM onet_activity_design WHERE need_id=?',(row[0],));self.db.commit();self.assertTrue(p.is_official(self.db,row[0]));self.assertIsNone(p.source_context(self.db,row[0]));self.assertEqual(discovery.route_contracts(self.db)['processed'],0)
 def test_alias_profiles_separate_and_bounded(self):
  x=registry.sync_next(self.db,ROOT,limit=8);self.assertEqual(x['source_kind'],'aliases');self.assertEqual(x['new_profiles'],8);self.assertGreater(x['alias_links'],0);self.assertEqual(x['needs_admitted'],0);self.assertEqual(self.db.execute('SELECT count(*) FROM discovery_needs').fetchone()[0],0)
 def test_full_alias_import_no_occupation_or_need_inflation(self):
  previous=0
  for _ in range(34):
   x=registry.sync_next(self.db,ROOT,32);self.assertEqual(x['occupation_codes'],1016);self.assertEqual(x['data_level_occupations'],923);self.assertEqual(x['candidate_tasks_for_study'],90);self.assertLessEqual(x['new_profiles'],32)
   current=x['cursor']['aliases'][0];self.assertGreaterEqual(current,previous);previous=current
   if x['complete']:break
  self.assertTrue(x['complete']);self.assertEqual(x['alias_links'],54295);self.assertEqual(self.db.execute('SELECT count(*) FROM discovery_needs').fetchone()[0],0)
  self.assertEqual(self.db.execute('pragma quick_check').fetchone(),('ok',))
 def test_source_file_tamper_is_refused(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'data.gz';path.write_bytes(onet.SOURCE_PATH.read_bytes()+b'!');row=onet.queued_candidate(self.db)
   with patch.object(onet,'SOURCE_PATH',path):self.assertIsNone(p.source_context(self.db,row[0]))
 def test_excludes_non_documentary_or_regulated_task(self):
  job={'Title':'Document records clerk','Description':'Administrative data records','O*NET-SOC Code':'43-4000.00'}
  self.assertTrue(scope.candidate(job,{'Task Type':'Core','Task':'Compile records and documents.'}))
  for t in ('Prepare medical records.','Maintain military records.','Prepare payment reports.','Operate machinery and record data.'):
   self.assertFalse(scope.candidate(job,{'Task Type':'Core','Task':t}),t)
if __name__=='__main__':unittest.main()
