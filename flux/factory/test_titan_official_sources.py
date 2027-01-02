"""Exercise native shared source scheduling without a live model or PC workload."""
import json,sqlite3,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import titan_profession_evidence as p
import titan_esco_admission as esco
import titan_esco_evidence_registry as registry
import titan_web_source_registry as web
import titan_local_design as design
import titan_discovery as discovery
import titan_innovation as innovation
ROOT=Path(__file__).resolve().parents[2]
class Response:
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def read(self,*args):return json.dumps({'done':True,'done_reason':'stop','response':json.dumps({'kind':'no_fit','gap':'missing_data_contract'})}).encode()
class OfficialSources(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.seed=sqlite3.connect(':memory:')
  cls.progress=[]
  for i in range(10):
   x=p.sync_all(cls.seed,ROOT);cls.progress.append(x)
   if x['esco'].get('candidate_skill_uris',0)>10:break
  assert cls.progress[-1]['esco']['candidate_skill_uris']>0
 @classmethod
 def tearDownClass(cls):cls.seed.close()
 def setUp(self):
  self.db=sqlite3.connect(':memory:');self.seed.backup(self.db);innovation.init(self.db)
  self.db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
  self.db.execute('CREATE TABLE local_design_attempts(need_id TEXT PRIMARY KEY,status TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 1,retry_after INTEGER NOT NULL DEFAULT 0,design_revision INTEGER NOT NULL DEFAULT 1)')
  self.db.execute('CREATE TABLE local_design_history(need_id TEXT,design_revision INTEGER,status TEXT,attempts INTEGER,retry_after REAL,PRIMARY KEY(need_id,design_revision))');self.db.commit()
 def tearDown(self):self.db.close()
 def test_source_rows_share_single_budget_and_separate_registries(self):
  before=(0,0,0,0,0)
  for x in self.progress:
   after=(x['rome']['processed'],x['esco']['processed'],x['web_cpa']['processed'],x['onet']['processed'],x['crosswalk_context']['processed']);self.assertLessEqual(sum(a-b for a,b in zip(after,before)),32);before=after
  self.assertGreater(before[0],0);self.assertGreater(before[1],0);self.assertGreater(before[2],0);self.assertGreater(before[3],0);self.assertGreater(before[4],0)
  self.assertEqual(self.db.execute('SELECT count(*) FROM discovery_needs').fetchone()[0],0);self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
 def test_mid_cycle_pressure_defers_remaining_sources(self):
  old=(registry.metrics(self.db,esco.SOURCE_SHA)['processed'],web.metrics(self.db)['processed'])
  values=iter([True,False,False,False,False]);x=p.sync_all(self.db,ROOT,should_continue=lambda:next(values))
  self.assertEqual(x['esco']['status'],'resource_deferred');self.assertEqual(x['onet']['status'],'resource_deferred');self.assertEqual(x['web_cpa']['status'],'resource_deferred');self.assertEqual(x['crosswalk_context']['status'],'resource_deferred')
  self.assertEqual((registry.metrics(self.db,esco.SOURCE_SHA)['processed'],web.metrics(self.db)['processed']),old)
 def test_resume_and_alternate_real_sources_under_existing_budget(self):
  a=p.queued_candidate(self.db);self.assertEqual(a[3],'rome_official');self.assertEqual(p.queued_candidate(self.db),a)
  p.mark_attempt(self.db,a[0]);b=p.queued_candidate(self.db);self.assertEqual(b[3],'esco_official');self.assertNotEqual(a[0],b[0]);self.assertEqual(p.queued_candidate(self.db),b)
  ctx=p.source_context(self.db,b[0]);self.assertIsNotNone(ctx);self.assertEqual(ctx['activity_evidence']['definition'],b[2]);self.assertTrue(b[4].startswith('http://data.europa.eu/esco/occupation/'))
  p.mark_attempt(self.db,b[0]);c=p.queued_candidate(self.db);self.assertEqual(c[3],'onet_official');self.assertNotEqual(c[0],a[0]);p.mark_attempt(self.db,c[0]);fourth=p.queued_candidate(self.db);self.assertEqual(fourth[3],'rome_official');self.assertNotEqual(fourth[0],a[0])
  self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
 def test_rome_source_membership_not_just_consistent_database(self):
  row=p.queued_candidate(self.db);self.assertEqual(row[3],'rome_official');self.assertIsNotNone(p.source_context(self.db,row[0]))
  self.db.execute("UPDATE rome_evidence_occupations SET name='invented' WHERE code=?",(row[4],));self.db.commit()
  self.assertIsNone(p.source_context(self.db,row[0]))
 def test_esco_real_source_deferral_and_single_proposal(self):
  p.source_turn(self.db);self.db.execute("UPDATE official_source_turn SET next_source='esco'");self.db.commit()
  before=self.db.execute('SELECT slot FROM rome_activity_schedule').fetchone()[0]
  with patch.object(design.urllib.request,'urlopen') as remote:
   x=design.propose(self.db,limit=1,review_enabled=True,before_request=lambda:False);remote.assert_not_called()
  self.assertEqual(x['status'],'resource_deferred');self.assertEqual(self.db.execute('SELECT slot FROM rome_activity_schedule').fetchone()[0],before)
  self.assertEqual(self.db.execute("SELECT next_source FROM official_source_turn").fetchone()[0],'esco')
  with patch.object(design.urllib.request,'urlopen',return_value=Response()) as remote:
   x=design.propose(self.db,limit=1,review_enabled=True);self.assertEqual(remote.call_count,1)
   prompt=json.loads(remote.call_args.args[0].data)['prompt'];self.assertIn('Le texte ESCO décrit une activité professionnelle',prompt);self.assertIn('skill_uri',prompt)
  self.assertEqual(x['proposal_no_fit'],1);self.assertEqual(self.db.execute('SELECT status FROM esco_activity_design').fetchone()[0],'attempted');self.assertEqual(self.db.execute('SELECT next_source FROM official_source_turn').fetchone()[0],'rome')
  self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
 def test_tamper_refused_and_no_heuristic_bypass(self):
  p.source_turn(self.db);self.db.execute("UPDATE official_source_turn SET next_source='esco'");self.db.commit();b=p.queued_candidate(self.db);self.assertEqual(b[3],'esco_official')
  ctx=p.source_context(self.db,b[0]);spec={'kind':'formula','expression':['a','b','add','c','sub']};self.assertTrue(design.stage_review(self.db,b[0],spec,[],{'title':b[1],'benefit':b[2],'occupation':b[4],'profession_context':ctx}))
  self.db.execute("UPDATE discovery_needs SET title='Comparer montants et tolerance' WHERE id=?",(b[0],));self.db.commit();self.assertIsNone(p.source_context(self.db,b[0]));self.assertEqual(discovery.route_contracts(self.db)['processed'],0)
  with patch.object(design.urllib.request,'urlopen') as remote:
   x=design.review_pending(self.db,1,'qwen3:4b',lambda:True);remote.assert_not_called()
  self.assertEqual(x['review_reasons'],{'invalid_snapshot':1});self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
  # The forged ESCO record cannot block the healthy ROME source.
  self.assertEqual(p.queued_candidate(self.db)[3],'rome_official')
 def test_marker_deleted_still_excluded_from_unreviewed_planner_and_router(self):
  p.source_turn(self.db);self.db.execute("UPDATE official_source_turn SET next_source='esco'");self.db.commit();b=p.queued_candidate(self.db)
  self.db.execute('DELETE FROM esco_activity_design WHERE need_id=?',(b[0],));self.db.commit();self.assertTrue(p.is_official(self.db,b[0]));self.assertIsNone(p.source_context(self.db,b[0]));self.assertEqual(discovery.route_contracts(self.db)['processed'],0)
  with patch.object(design.urllib.request,'urlopen') as remote:
   result=design.propose(self.db,limit=1,review_enabled=False);remote.assert_not_called()
  self.assertEqual(result['accepted'],0)
if __name__=='__main__':unittest.main()
