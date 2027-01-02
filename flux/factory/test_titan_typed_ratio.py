"""One compositional typed ratio product from exact source needs; native queue."""
import hashlib,json,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from contextlib import closing,ExitStack
from unittest.mock import patch
import titan_typed_ratio as r,titan_typed_ratio_source as s,titan_typed_ratio_review as formal
import titan_local_design as design,titan_innovation as i,titan_discovery as discovery,titan_design,titan_build,build_utilities,factory,factory_control as control
class TypedRatioTests(unittest.TestCase):
 def setUp(self):
  self.db=sqlite3.connect(':memory:');i.init(self.db);design.ensure_attempt_tables(self.db)
  self.db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)');self.db.commit();self.all_sources=s.source_rows();self.sources={k:v for k,v in self.all_sources.items() if v[:3] in {(j,t,b) for j,t,b,_,_ in s.REQUIREMENTS}}
 def tearDown(self):self.db.close()
 def add(self,key=None):
  with self.db:
   for k,x in self.sources.items():
    if key is not None and k!=key:continue
    self.db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',(k,*x[:4]))
 def review(self,db=None):
  db=db or self.db
  with patch.object(design.urllib.request,'urlopen') as remote:
   out=design.review_pending(db,1,'formal-source-typed-ratio-v1',lambda:True,formal_only=True);remote.assert_not_called()
  return out
 def test_generic_synthesis_exact_source_three_roles_and_independent_native(self):
  spec={'kind':r.KIND,'program':r.synthesize()};raw=design.canonical_candidate(spec)
  self.assertEqual(len(self.sources),3);self.assertEqual({x[0] for x in self.sources.values()},{'D1502','D1414','I1325'})
  for job,title,benefit,rev,mapping in self.sources.values():self.assertEqual(formal.prove(raw,{'occupation':job,'title':title,'benefit':benefit,'role_mapping':mapping})['version'],formal.VERSION)
  proof=r.verify_typed_ratio(spec,r.compile_typed_ratio(spec));self.assertEqual((proof['cases'],proof['valid_cases']),(128,128))
 def test_native_pipeline_one_product_three_verified_sources(self):
  self.add();self.assertEqual(s.recover(self.db),1);self.assertEqual(self.review()['accepted'],1)
  key,raw=self.db.execute('SELECT id,contract FROM innovation_needs').fetchone();spec=json.loads(raw);sku='FLUX-PY-INNOV-'+key.upper()
  with tempfile.TemporaryDirectory() as name,patch.object(build_utilities,'PROGRAMS',{}):
   root=Path(name).resolve();self.assertEqual(i.evaluate_pending(self.db,root)['fixture_passed'],1);self.assertEqual(i.auto_review(self.db,{},{})['approved'],1)
   self.assertTrue(i.capability_verified(self.db,key,spec));self.assertEqual(i.load_approved(self.db,build_utilities.PROGRAMS),1)
   titan_design.seed(self.db);self.assertTrue(titan_build.run(self.db,root,factory.inspect,factory.privacy_gate)[0]['built']);archive=root/'output'/'utilities'/(sku+'.zip');self.assertTrue(archive.exists());digest=hashlib.sha256(archive.read_bytes()).hexdigest()
   for _ in range(2):self.assertEqual(s.recover(self.db),1);self.assertEqual(self.review()['duplicate'],1)
   self.assertEqual(s.recover(self.db),0);self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],1)
   self.assertEqual(self.db.execute('SELECT count(*) FROM discovery_contract_links WHERE contract_id=?',(key,)).fetchone()[0],3)
   self.assertEqual(discovery.public_specific_occupations(self.db).get(sku),['D1414','D1502','I1325'])
   titan_design.seed(self.db);self.assertEqual(titan_build.run(self.db,root,factory.inspect,factory.privacy_gate),[]);self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),digest)
   self.assertEqual(i.metrics(self.db,root,build_utilities.PROGRAMS)['manufactured_products'],1)
   self.assertEqual(i.public_titles(self.db)[sku],r.TITLE)
   with zipfile.ZipFile(archive) as z:self.assertIn('statut cible',z.read('GUIDE-FR.txt').decode('utf8'));self.assertIn('launcher.py',z.namelist())
 def test_generic_source_grammar_independent_of_profession_and_no_variant(self):
  spec={'kind':r.KIND,'program':r.synthesize()};raw=design.canonical_candidate(spec);key=hashlib.sha256(raw.encode()).hexdigest()
  extra={k:v for k,v in self.all_sources.items() if k not in self.sources};self.assertGreaterEqual(len(extra),15)
  for job,t,b,rev,m in extra.values():self.assertEqual(formal.prove(raw,{'occupation':job,'title':t,'benefit':b,'role_mapping':m})['version'],formal.VERSION)
  # Retain exact old product proof; subsequent generic discoveries link one
  # existing functional identity and never create a new product per occupation.
  self.add();self.assertEqual(s.recover(self.db),1);self.assertEqual(self.review()['accepted'],1)
  for need,source in list(sorted(extra.items()))[:4]:
   with self.db:self.db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',(need,*source[:4]))
  for _ in range(6):
   self.assertEqual(s.recover(self.db),1);self.assertEqual(self.review()['duplicate'],1)
  self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],1)
  self.assertEqual(self.db.execute('SELECT count(*) FROM discovery_contract_links WHERE contract_id=?',(key,)).fetchone()[0],7)
  self.assertIsNone(s.general_roles('Proportion de dossiers classés par canal','Calculer la part des statuts déclarés clos par canal'))
  self.assertIsNone(s.general_roles('Proportion de dossiers classés par canal','Calculer la part des statuts déclarés classés parmi les fiches fictives'))
  self.assertIsNone(s.general_roles('Proportion de dossiers classés par canal','Calculer la part des statuts déclarés classés puis modifier les dossiers'))
 def test_tampered_snapshot_no_review_or_admission(self):
  self.add();self.assertEqual(s.recover(self.db),1);need,raw,ctx=self.db.execute('SELECT need_id,contract,context FROM ecc_design_reviews').fetchone();data=json.loads(ctx);data['role_mapping']['trace_role']='invented';changed=design.review_digest(raw,design.validate_role_mapping(json.loads(raw),data['role_mapping']));self.db.execute('UPDATE ecc_design_reviews SET proposal_sha256=?,context=?',(changed,json.dumps(data,ensure_ascii=False)));self.db.commit()
  self.assertEqual(self.review()['review_reasons'],{'invalid_snapshot':1});self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
 def test_unlinked_typed_prototype_never_approved(self):
  spec={'kind':r.KIND,'program':r.synthesize()};key=i.intake(self.db,dict(spec,evidence='unlinked technical prototype'))
  with tempfile.TemporaryDirectory() as name:self.assertEqual(i.evaluate_pending(self.db,Path(name).resolve())['fixture_passed'],1)
  self.assertEqual(i.auto_review(self.db,{},{})['approved'],0);self.assertFalse(i.capability_verified(self.db,key,spec))
 def test_conservative_preexisting_same_group_mean_prevents_new_variant(self):
  self.add();raw=json.dumps({'kind':'group_formula','expression':['a','10000','mul'],'reduction':'mean_floor'},sort_keys=True,separators=(',',':'));key=hashlib.sha256(raw.encode()).hexdigest();self.db.execute("INSERT INTO innovation_needs VALUES(?,?,?,'design_approved')",(key,raw,'existing rounded grouped ratio'));self.db.commit()
  self.assertEqual(s.recover(self.db),0);self.assertEqual(self.db.execute('SELECT count(*) FROM ecc_design_reviews').fetchone()[0],0)
 def test_no_typed_contract_accepted_on_unobserved_or_uncertified_source(self):
  import copy
  spec={'kind':r.KIND,'program':r.synthesize()};raw=design.canonical_candidate(spec);_,source=next(iter(self.sources.items()));job,t,b,rev,m=source
  with self.assertRaises(ValueError):formal.prove(raw,{'occupation':job,'title':t,'benefit':b+' ou estimation','role_mapping':m})
  p=copy.deepcopy(spec);p['program']['algebra']['policy']='all'
  with self.assertRaises(ValueError):design.canonical_candidate(p)
  self.assertNotIn(r.KIND,design.REVIEWED_KINDS)
 def test_actual_factory_formal_slot_to_native_queue_then_no_duplicate(self):
  from contextlib import ExitStack
  with tempfile.TemporaryDirectory() as name,ExitStack() as stack:
   root=Path(name).resolve();stack.enter_context(patch.object(factory,'STATE',root));stack.enter_context(patch.object(factory,'titan_selftest',return_value=True));stack.enter_context(patch.object(control,'resource_snapshot',return_value={'available_memory_bytes':8*control.GIB,'disk_free_bytes':15*control.GIB,'cpu_count':4,'load_per_cpu':0.0}))
   for attr in ('RULE_CONTRACTS','AGGREGATE_CONTRACTS','INTEGRITY_CONTRACTS','ALLOCATION_CONTRACTS','CURATED_WORKFLOW_CONTRACTS','PROGRAMS'):stack.enter_context(patch.object(build_utilities,attr,{}))
   # Use exact existing ROME-sector source rows only, not fictitious needs.
   stack.enter_context(patch.object(discovery,'discover',return_value={'source_missing':True}));stack.enter_context(patch.object(discovery,'discover_occupations',return_value={'source_missing':True}));stack.enter_context(patch.object(factory.control_api,'stage_pressure',return_value=False))
   settings=control.defaults();settings['ollama']='off';settings['modules']['web']=False;settings['modules']['publication']=False;control.save(root,settings)
   with closing(sqlite3.connect(root/'titan-queue.db')) as db:
    i.init(db);design.ensure_attempt_tables(db);db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
    with db:
     for k,x in self.sources.items():db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',(k,*x[:4]))
   factory.titan_plan(settings);spec={'kind':r.KIND,'program':r.synthesize()};key=hashlib.sha256(design.canonical_candidate(spec).encode()).hexdigest();archive=root/'output'/'utilities'/('FLUX-PY-INNOV-'+key.upper()+'.zip');self.assertTrue(archive.exists())
   digest=hashlib.sha256(archive.read_bytes()).hexdigest();factory.titan_plan(settings);factory.titan_plan(settings);self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),digest)
   with closing(sqlite3.connect(root/'titan-queue.db')) as db:
    self.assertEqual(db.execute('SELECT count(*) FROM titan_tasks WHERE state="built"').fetchone()[0],1);self.assertEqual(db.execute('SELECT count(*) FROM discovery_contract_links WHERE contract_id=?',(key,)).fetchone()[0],3);self.assertEqual(i.metrics(db,root,build_utilities.PROGRAMS)['manufactured_products'],1)
   import pilot_qualification
   with patch.object(factory,'discover',return_value=[]),patch.object(pilot_qualification,'qualify_one_product'):
    factory.cycle(publish=False)
   feed=json.loads((root/'public-catalog.json').read_text(encoding='utf8'));product=next(x for x in feed['products'] if x['sku']=='FLUX-PY-INNOV-'+key.upper());self.assertEqual((product['title'],product['description'],product['occupation_codes'],product['payment_enabled'],product['sha256']),(r.TITLE,r.DESCRIPTION,['D1414','D1502','I1325'],False,digest))
if __name__=='__main__':unittest.main()
