import hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import titan_dataflow as flow
import titan_dataflow_source as source
import titan_local_design as design
import titan_innovation as innovation
ROOT=Path(__file__).resolve().parents[2]

class DataflowTests(unittest.TestCase):
 def setUp(self):
  self.db=sqlite3.connect(':memory:');innovation.init(self.db)
  self.db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
  self.db.execute('CREATE TABLE local_design_attempts(need_id TEXT PRIMARY KEY,status TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 1,retry_after INTEGER NOT NULL DEFAULT 0,design_revision INTEGER NOT NULL DEFAULT 1)')
  self.db.execute('CREATE TABLE local_design_history(need_id TEXT,design_revision INTEGER,status TEXT,attempts INTEGER,retry_after REAL,PRIMARY KEY(need_id,design_revision))');self.db.commit();self.candidates=source.public_candidates()
 def tearDown(self):self.db.close()
 def add(self,key,prior='no_fit'):
  job,t,b,rev,spec,mapping,kind=self.candidates[key]
  self.db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',(key,job,t,b,rev))
  if prior:self.db.execute('INSERT INTO local_design_attempts VALUES(?,?,?,?,?)',(key,prior,1,0,design.DESIGN_REVISION))
  self.db.commit()
 def key(self,job):return next(k for k,x in self.candidates.items() if x[0]==job)
 def claim(self):
  source.init(self.db);self.db.execute('UPDATE local_dataflow_schedule SET slot=0');self.db.commit();return source.recover(self.db)
 def test_full_source_generic_synthesis_no_duplicates_by_profession(self):
  self.assertEqual(len(self.candidates),3);self.assertEqual({x[0] for x in self.candidates.values()},{'B1610','C1105','N1301'})
  programs={design.canonical_candidate(x[4]) for x in self.candidates.values()};self.assertEqual(len(programs),2)
  for x in self.candidates.values():
   p=x[4]['program'];forbidden=flow.canonical_program(p);self.assertEqual(p,forbidden)
   self.assertTrue(all(flow.run(p,r)==e for r,e in [source.examples(x[-1],i) for i in (9872,9873,9874)]))
 def test_native_technical_proof_and_fingerprint(self):
  for job in ['B1610','N1301']:
   spec=self.candidates[self.key(job)][4]; proof=flow.verify_dataflow(spec,flow.compile_dataflow(spec));self.assertEqual(proof['valid_cases'],128);self.assertEqual(proof['validator'],flow.DATAFLOW_VALIDATOR)
  s=self.candidates[self.key('B1610')][4];a=flow.verify_dataflow(s,flow.compile_dataflow(s));v=self.candidates[self.key('C1105')][4];b=flow.verify_dataflow(v,flow.compile_dataflow(v));self.assertEqual(a['fingerprint'],b['fingerprint'])
 def test_native_pipeline_with_independent_formal_proof(self):
  k=self.key('N1301');self.add(k);self.assertEqual(self.claim(),1)
  self.assertEqual(self.db.execute('SELECT status FROM ecc_design_reviews').fetchone()[0],'pending');self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
  with patch.object(design.urllib.request,'urlopen') as remote:
   review=design.review_pending(self.db,1,'qwen3:4b',lambda:True);remote.assert_not_called()
  self.assertEqual(review['formal_reviews'],1);self.assertEqual(review['review_requests'],0)
  self.assertEqual(self.db.execute('SELECT reviewer_model FROM ecc_design_reviews').fetchone()[0],'formal-source-algebra-v1')
  self.assertEqual(review['review_reasons'],{'fit':1})
  row=self.db.execute('SELECT id,contract,status FROM innovation_needs').fetchone();self.assertEqual(row[2],'review_required')
  with tempfile.TemporaryDirectory() as d:
   r=innovation.evaluate_pending(self.db,Path(d));self.assertEqual(r['fixture_passed'],1)
  r=innovation.auto_review(self.db,{},{});self.assertEqual(r['approved'],1);self.assertTrue(innovation.capability_verified(self.db,row[0],json.loads(row[1])))
  programs={};self.assertEqual(innovation.load_approved(self.db,programs),1);self.assertEqual(len(programs),1)
 def test_public_metier_metadata_exact_source_and_certificate(self):
  import titan_discovery as discovery
  k=self.key('N1301');self.add(k);self.assertEqual(self.claim(),1)
  self.assertEqual(design.review_pending(self.db,1,'formal-source-algebra-v1',lambda:True,formal_only=True)['accepted'],1)
  key=self.db.execute('SELECT id FROM innovation_needs').fetchone()[0]
  with tempfile.TemporaryDirectory() as d:self.assertEqual(innovation.evaluate_pending(self.db,Path(d))['fixture_passed'],1)
  self.assertEqual(innovation.auto_review(self.db,{},{})['approved'],1)
  sku='FLUX-PY-INNOV-'+key.upper()
  self.assertEqual(discovery.public_specific_occupations(self.db),{sku:['N1301']})
  self.db.execute("UPDATE discovery_needs SET benefit='tampered' WHERE id=?",(k,));self.db.commit()
  self.assertEqual(discovery.public_specific_occupations(self.db),{})
 def test_tampered_mapping_or_program_refused_before_model(self):
  k=self.key('N1301');self.add(k);self.assertEqual(self.claim(),1)
  digest,raw,ctx=self.db.execute('SELECT proposal_sha256,contract,context FROM ecc_design_reviews').fetchone();data=json.loads(ctx);data['role_mapping']['trace_role']='invented'
  changed=design.review_digest(raw,design.validate_role_mapping(json.loads(raw),data['role_mapping']))
  with self.db:self.db.execute('UPDATE ecc_design_reviews SET proposal_sha256=?,context=?',(changed,json.dumps(data,ensure_ascii=False)))
  with patch.object(design.urllib.request,'urlopen') as remote:
   r=design.review_pending(self.db,1,'qwen3:4b',lambda:True);remote.assert_not_called()
  self.assertEqual(r['review_reasons'],{'invalid_snapshot':1});self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
 def test_additive_source_change_does_not_invalidate_exact_record(self):
  k=self.key('N1301');self.add(k);self.assertEqual(self.claim(),1);digest,raw,ctx=self.db.execute('SELECT proposal_sha256,contract,context FROM ecc_design_reviews').fetchone()
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'systems.json';rows=json.loads(source.SOURCE.read_bytes());rows['ZZZ']=[{'title':'Unrelated','benefit':'Unrelated'}];p.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
   with patch.object(source,'SOURCE',p):self.assertTrue(source.matches(self.db,k,digest,raw,json.loads(ctx)))
   for item in rows['N1301']:
    if item['title']=='Activite distance':item['benefit']+=' ou estimation'
   p.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
   with patch.object(source,'SOURCE',p):self.assertFalse(source.matches(self.db,k,digest,raw,json.loads(ctx)))
 def test_old_different_rejection_kept(self):
  k=self.key('N1301');self.add(k,prior='rejected');raw=design.canonical_candidate({'kind':'formula','expression':['a','b','add','c','sub']});digest=design.review_digest(raw,None)
  self.db.execute('INSERT INTO ecc_design_reviews(need_id,proposal_sha256,contract,trace,context,status,reason,role_revision) VALUES(?,?,?,?,?,?,?,?)',(k,digest,raw,'[]','{}','reject','need_mismatch',design.ROLE_REVISION));self.db.commit()
  self.assertEqual(self.claim(),1);self.assertEqual(self.db.execute('SELECT status FROM ecc_design_reviews WHERE proposal_sha256=?',(digest,)).fetchone()[0],'reject');self.assertEqual(self.db.execute('SELECT count(*) FROM ecc_design_reviews').fetchone()[0],2)
 def test_unrelated_dataflow_no_business_approval(self):
  spec=self.candidates[self.key('B1610')][4];key=innovation.intake(self.db,**{'need':dict(spec,evidence='isolated unlinked prototype')})
  with tempfile.TemporaryDirectory() as d:r=innovation.evaluate_pending(self.db,Path(d));self.assertEqual(r['fixture_passed'],1)
  self.assertEqual(innovation.auto_review(self.db,{},{})['approved'],0);self.assertFalse(innovation.capability_verified(self.db,key,spec))
 def test_independent_formal_review_rejects_wrong_operations_and_ambiguous_source(self):
  import titan_formal_review as formal
  key=self.key('N1301');job,t,b,rev,spec,mapping,kind=self.candidates[key];ctx={'occupation':job,'title':t,'benefit':b,'role_mapping':mapping};raw=design.canonical_candidate(spec)
  self.assertEqual(formal.prove(raw,ctx)['theorem'],'sum_traceable_product')
  wrong=dict(spec,program=dict(spec['program'],expression=['agg','sum',['add',['field','a'],['field','b']]]))
  with self.assertRaises(ValueError):formal.prove(design.canonical_candidate(wrong),ctx)
  for alter in [dict(ctx,benefit='Additionne les coûts déclarés par zone et devise, avec ou sans preuve.'),dict(ctx,benefit=b+' ou estimation.'),dict(ctx,role_mapping=dict(mapping,unit_role='invente')),dict(ctx,title='Dossier fictif')]:
   with self.assertRaises(ValueError):formal.prove(raw,alter)
  for bad in [dict(spec,program=dict(spec['program'],policy='all')),dict(spec,program=dict(spec['program'],expression=['agg','min',['mul',['field','a'],['field','b']]]))]:
   with self.assertRaises(ValueError):formal.prove(design.canonical_candidate(bad),ctx)
 def test_formal_only_does_not_wait_for_pending_model(self):
  k=self.key('N1301');self.add(k);ordinary='ordinary';self.db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',(ordinary,'X','Other','Other','old'));self.db.execute('INSERT INTO local_design_attempts VALUES(?,?,?,?,?)',(ordinary,'review_pending',1,0,design.DESIGN_REVISION));dummy={'kind':'formula','expression':['a','b','add','c','sub']};self.assertTrue(design.stage_review(self.db,ordinary,dummy,[],{'title':'Other','benefit':'Other','occupation':'X'}))
  self.assertEqual(self.claim(),1)
  with patch.object(design.urllib.request,'urlopen') as remote:
   r=design.review_pending(self.db,1,'formal-source-algebra-v1',lambda:True,formal_only=True);remote.assert_not_called()
  self.assertEqual(r.get('formal_reviews'),1);self.assertEqual(r['accepted'],1);self.assertEqual(self.db.execute('SELECT status FROM ecc_design_reviews WHERE need_id=?',(ordinary,)).fetchone()[0],'pending')
 def test_model_only_acceptance_cannot_approve_without_formal_certificate(self):
  k=self.key('N1301');self.add(k);self.assertEqual(self.claim(),1)
  raw=self.db.execute('SELECT contract FROM ecc_design_reviews').fetchone()[0];spec=json.loads(raw);design.accept_candidate(self.db,k,spec,[])
  self.db.execute("UPDATE ecc_design_reviews SET status='accept',reason='fit',reviewer_model='qwen3:4b'");self.db.commit()
  with tempfile.TemporaryDirectory() as d:self.assertEqual(innovation.evaluate_pending(self.db,Path(d))['fixture_passed'],1)
  self.assertEqual(innovation.auto_review(self.db,{},{})['approved'],0)
 def test_invalid_unsafe_syntax_and_unknown_input(self):
  p=self.candidates[self.key('N1301')][4]['program']
  for expr in [['__import__','os'],['field','a'],['agg','sum',['field','c']],['agg','sum',['agg','sum',['field','a']]]]:
   with self.assertRaises((ValueError,TypeError)):flow.validate_program(dict(p,expression=expr))
  for row in [dict(group_id='A',unit='=bad',record_id='x',observed=True,a=1,b=2),dict(group_id='A',unit='kg',record_id='x',observed=True,a=1,b=None)]:
   with self.assertRaises(ValueError):flow.run(p,[row])

if __name__=='__main__':unittest.main()
