import json,sqlite3,tempfile,unittest,shutil
from pathlib import Path
from unittest.mock import patch
import titan_profession_evidence as p
import titan_local_design as design
import titan_innovation as innovation
ROOT=Path(__file__).resolve().parents[2]

class EvidenceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.full=sqlite3.connect(':memory:')
  cls.batches=[]
  for _ in range(70):
   x=p.sync(cls.full,ROOT);cls.batches.append(x)
   if x['status']=='complete':break
  assert cls.batches[-1]['status']=='complete'
 @classmethod
 def tearDownClass(cls):cls.full.close()
 def setUp(self):self.db=sqlite3.connect(':memory:');self.full.backup(self.db)
 def tearDown(self):self.db.close()
 def test_actual_complete_official_source_without_site_domains(self):
  self.assertEqual(len(self.batches),61)
  self.assertTrue(all(x['new_occupations']<=32 for x in self.batches))
  result=p.counts(self.db);self.assertEqual({k:result[k] for k in ('occupations','links','skills')},p.EXPECTED_COUNTS)
  self.assertFalse(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='rome_taxonomy_links'").fetchone())
  self.assertGreater(result['eligible_distinct_skills'],1000)
  self.assertFalse(result['source_is_product']);self.assertFalse(result['market_demand_verified'])
  self.assertFalse(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='innovation_needs'").fetchone())
  self.assertEqual(p.sync(self.db,ROOT)['new_links'],0)
 def test_source_hash_corruption_refused(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);f=root/'flux/factory/sources/rome63-activities.jsonl.gz';f.parent.mkdir(parents=True);f.write_bytes(b'fake')
   db=sqlite3.connect(':memory:');self.assertEqual(p.sync(db,root)['status'],'source_integrity_failed');self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='rome_evidence_activities'").fetchone());db.close()
 def test_candidates_distinct_source_identity_and_no_intake(self):
  keys=[];skills=set()
  for _ in range(10):
   k=p.admit_next(self.db);self.assertIsNotNone(k);keys.append(k);ctx=p.source_context(self.db,k);self.assertIsNotNone(ctx)
   skill=ctx['activity_evidence']['skill_code'];self.assertNotIn(skill,skills);skills.add(skill);self.assertFalse(ctx['activity_evidence']['market_demand_verified'])
   self.assertIsNone(p.admit_next(self.db));p.mark_attempt(self.db,k)
  self.assertEqual(len(keys),len(set(keys)))
  self.assertFalse(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='innovation_needs'").fetchone())
  with self.db:self.db.execute("UPDATE discovery_needs SET title='tampered' WHERE id=?",(keys[0],))
  self.assertIsNone(p.source_context(self.db,keys[0]))
 def test_exclude_non_read_only_and_physical_actuation(self):
  for label in ('Réaliser ou adapter les réglages des brûleurs à partir de commande centralisée','Gérer des dossiers pour la fabrication de missiles','Calculer le dosage de médicaments pour patients','Passer commande auprès des fournisseurs','Gérer les stocks et passer commande auprès des fournisseurs'):
   self.assertFalse(p.candidate({'label':label,'definition':''},{'name':'métier'}),label)
 def setup_planner(self):
  innovation.init(self.db)
  self.db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
  self.db.execute("CREATE TABLE local_design_attempts(need_id TEXT PRIMARY KEY,status TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 1,retry_after INTEGER NOT NULL DEFAULT 0,design_revision INTEGER NOT NULL DEFAULT 1)")
  self.db.execute('CREATE TABLE local_design_history(need_id TEXT,design_revision INTEGER,status TEXT,attempts INTEGER,retry_after REAL,PRIMARY KEY(need_id,design_revision))')
  self.db.commit()
 def test_no_idle_starvation_and_before_request_safety(self):
  self.setup_planner();before=self.db.execute('SELECT slot FROM rome_activity_schedule').fetchone()[0]
  with patch.object(design.urllib.request,'urlopen') as remote:
   result=design.propose(self.db,limit=1,review_enabled=True,before_request=lambda:False);remote.assert_not_called()
  self.assertEqual(result['status'],'resource_deferred');self.assertEqual(self.db.execute('SELECT slot FROM rome_activity_schedule').fetchone()[0],before)
  self.assertEqual(self.db.execute('SELECT count(*) FROM rome_activity_design WHERE status=\'queued\'').fetchone()[0],1)
  key=self.db.execute('SELECT need_id FROM rome_activity_design').fetchone()[0]
  class Response:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,*args):return json.dumps({'done':True,'done_reason':'stop','response':json.dumps({'kind':'no_fit','gap':'missing_data_contract'})}).encode()
  with patch.object(design.urllib.request,'urlopen',return_value=Response()) as remote:
   result=design.propose(self.db,limit=1,review_enabled=True);self.assertEqual(remote.call_count,1)
   prompt=json.loads(remote.call_args.args[0].data)['prompt'];self.assertIn('Le texte ROME décrit une activité professionnelle',prompt);self.assertIn('activity_evidence',prompt)
  self.assertEqual(result['proposal_no_fit'],1);self.assertEqual(self.db.execute('SELECT status FROM rome_activity_design WHERE need_id=?',(key,)).fetchone()[0],'attempted')
  self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
 def test_reserved_slot_with_ordinary_needs(self):
  self.setup_planner()
  for i in range(8):self.db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',(f'other-{i}',f'X{i}','Contrôle documentaire','Vérifier références','old'))
  self.db.commit();self.assertIsNone(p.schedule_position(self.db,1));p.charge_slot(self.db);self.assertIsNone(p.schedule_position(self.db,1));p.charge_slot(self.db);self.assertEqual(p.schedule_position(self.db,1),0)
  self.assertIsNotNone(p.queued_candidate(self.db));p.charge_slot(self.db);self.assertIsNone(p.schedule_position(self.db,1))
 def test_tampered_review_snapshot_rejected_before_model(self):
  self.setup_planner();key=p.admit_next(self.db);ctx=p.source_context(self.db,key);occ,title,benefit=self.db.execute('SELECT occupation,title,benefit FROM discovery_needs WHERE id=?',(key,)).fetchone()
  context={'title':title,'benefit':benefit,'occupation':occ,'profession_context':ctx};spec={'kind':'formula','expression':['a','b','add','c','sub']};self.assertTrue(design.stage_review(self.db,key,spec,[],context))
  with self.db:self.db.execute("UPDATE discovery_needs SET benefit='tampered' WHERE id=?",(key,))
  with patch.object(design.urllib.request,'urlopen') as remote:
   res=design.review_pending(self.db,1,'qwen3:4b',lambda:True);remote.assert_not_called()
  self.assertEqual(res['review_reasons'],{'invalid_snapshot':1});self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)

if __name__=='__main__':unittest.main()
