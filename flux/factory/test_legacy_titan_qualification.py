import io,os,unittest,zipfile
from unittest.mock import patch
import factory
import legacy_titan_qualification as q

def fixture(name,spec=None):
 h,c,f,e,b=q.contract_definition(name,spec)
 members={'app.py':q.utilities.source(h,c,b).encode(),'example.csv':(h+'\n'+f).encode(),'README.txt':b'Existing synthetic test fixture.', 'START.bat':b'@echo off\r\npy -3.12 app.py example.csv result.csv\r\n'}
 if q.PROFILES[name].get('modern_pack') or name in ('LOGISTICS-CARTON-DIMENSION-MATCH','TRANSLATION-REVERSE-WORKDAY-SCHEDULE'):members.update({'launcher.py':q.utilities.PROFESSION_LAUNCHER.encode(),'GUIDE-FR.txt':b'Existing guide','START.bat':q.START})
 return q.zip_members(members)

class LegacyQualificationTests(unittest.TestCase):
 def test_exact_revisions_preserve_original_and_reject_wrong_digest(self):
  for name,p in q.PROFILES.items():
   with self.subTest(name=name):
    spec=p.get('contract')
    if p.get('kind')=='allocation':
     spec={'kind':'allocation','identifier':'request_id','resource':'resource','available':'available','requested':'requested','priority':'priority'}
     p={**p,'sku':'FLUX-PY-INNOV-'+q.dynamic.canonical_id(spec)}
    with patch.dict(q.PROFILES,{name:p}):
     raw=fixture(name,spec)
     with self.assertRaises(ValueError):q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec)
    with patch.dict(q.PROFILES,{name:{**p,'archive_sha256':q.recovery.sha(raw)}}):
     candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec)
     self.assertEqual(candidate,q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec))
     with zipfile.ZipFile(io.BytesIO(raw)) as z,zipfile.ZipFile(io.BytesIO(candidate)) as c:
      self.assertEqual(z.read('example.csv'),c.read('example.csv'));self.assertEqual(z.read('README.txt'),c.read('README.txt'));self.assertNotEqual(z.read('app.py'),c.read('app.py'))
     result=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec)
     self.assertEqual(result['input_rows'],p['input_rows']);self.assertEqual(result['expected_rows'],p['output_rows']);self.assertEqual(result['windows'],os.name=='nt');self.assertFalse(result['payment_enabled'])
 def test_critical_path_preserves_existing_product_and_tests_independent_graphs(self):
  name='PROJECT-DEPENDENCY-SCHEDULE';p=q.PROFILES[name];raw=fixture(name)
  self.assertEqual(q.revision_scope(name,p,'legacy-safe2'),(5000,4000,10))
  self.assertEqual(q.revision_scope(name,p,'legacy-pro3'),(5000,4000,14))
  h,c,f,e,b=q.contract_definition(name)
  self.assertEqual(q.recovery.sha(q.utilities.source(h,c,b).encode()),p['source_sha256'])
  with patch.dict(q.PROFILES,{name:{**p,'archive_sha256':q.recovery.sha(raw)}}):
   upgraded=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate)
   receipt=q.verify(upgraded,name,factory.inspect_members,factory.privacy_gate)
   self.assertEqual(receipt['checks'],14);self.assertEqual(receipt['critical_customer_rows'],20000);self.assertGreaterEqual(receipt['critical_customer_ms'],0)
   print('critical path 20 000 tasks in %d ms'%receipt['critical_customer_ms'],flush=True)
   with zipfile.ZipFile(io.BytesIO(upgraded)) as z:
    self.assertEqual(z.read('app.py'),q.hardened(q.utilities.source(h,c,b)).encode())
    self.assertIn('CHEMIN-CRITIQUE.bat',z.namelist());self.assertIn('CRITIQUE-MODELE.csv',z.namelist())
 def test_critical_path_maximum_input_rows(self):
  import csv,sys,subprocess,tempfile,time
  from pathlib import Path
  name='PROJECT-DEPENDENCY-SCHEDULE';h,c,f,e,b=q.contract_definition(name)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=root/'critical.py';src=root/'network.csv';dst=root/'result.csv'
   app.write_text(q.critical_path_source(q.hardened(q.utilities.source(h,c,b))),encoding='utf8')
   n=100000
   with src.open('w',encoding='utf8',newline='') as stream:
    w=csv.writer(stream);w.writerow(h.split(','));w.writerows((f'T{i:06}',f'T{i-1:06}' if i else '',i%2) for i in range(n))
   start=time.perf_counter();subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],check=True,capture_output=True,timeout=60)
   elapsed=time.perf_counter()-start
   with dst.open(encoding='utf8',newline='') as stream:
    reader=csv.reader(stream);self.assertEqual(next(reader),q.CRITICAL_COLUMNS.split(','))
    for i,r in enumerate(reader):
     base=i//2;self.assertEqual(r,[f'T{i:06}',str(base),str(base+i%2),str(base),str(base+i%2),'0','0',str(n//2),'yes'])
    self.assertEqual(reader.line_num,n+1)
   print('critical path 100000 tasks (incl. zero-day milestones) in %.3f s'%elapsed,flush=True)
   with src.open('a',encoding='utf8',newline='') as stream:csv.writer(stream).writerow(['EXTRA','',1])
   bad=root/'oversized.csv';self.assertNotEqual(subprocess.run([sys.executable,'-I',str(app),str(src),str(bad)],capture_output=True,timeout=60).returncode,0);self.assertFalse(bad.exists())
 def test_bidirectional_trace_exact_provenance_and_independent_graph_oracle(self):
  name='LOT-TRACEABILITY-IMPACT';p=q.PROFILES[name];raw=fixture(name)
  self.assertEqual(q.revision_scope(name,p,'legacy-safe2'),(5000,5000,10))
  self.assertEqual(q.revision_scope(name,p,'legacy-pro3'),(5000,5000,14))
  h,c,f,e,b=q.contract_definition(name)
  self.assertEqual(q.recovery.sha(q.utilities.source(h,c,b).encode()),p['source_sha256'])
  with patch.dict(q.PROFILES,{name:{**p,'archive_sha256':q.recovery.sha(raw)}}):
   upgraded=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate)
   receipt=q.verify(upgraded,name,factory.inspect_members,factory.privacy_gate)
   self.assertEqual(receipt['checks'],14);self.assertEqual(receipt['trace_customer_rows'],20000);self.assertGreaterEqual(receipt['trace_customer_ms'],0)
   print('bidirectional lot trace 20 000 nodes in %d ms'%receipt['trace_customer_ms'],flush=True)
   with zipfile.ZipFile(io.BytesIO(upgraded)) as z:
    self.assertEqual(z.read('app.py'),q.hardened(q.utilities.source(h,c,b)).encode())
    self.assertIn('TRACE-AMONT-AVAL.bat',z.namelist());self.assertIn('TRACE-MODELE.csv',z.namelist())
 def test_bidirectional_trace_caps_and_exact_cycles(self):
  import csv,sys,subprocess,tempfile,time
  from pathlib import Path
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=root/'trace.py';src=root/'network.csv';dst=root/'result.csv'
   app.write_text(q.trace_source(),encoding='utf8')
   def run(rows,out):
    src.write_bytes(q.example_csv(q.TRACE_INPUT,rows));return subprocess.run([sys.executable,'-I',str(app),str(src),str(out)],capture_output=True,timeout=60)
   n=100000;center=n//2
   chain=[['link',f'L{i:06}',f'L{i+1:06}'] for i in range(n-1)]+[['focus',f'L{center:06}','']]
   start=time.perf_counter();self.assertEqual(run(chain,dst).returncode,0);elapsed=time.perf_counter()-start
   with dst.open(encoding='utf8',newline='') as stream:
    reader=csv.reader(stream);self.assertEqual(next(reader),q.TRACE_COLUMNS.split(','));self.assertEqual(next(reader),[f'L{center:06}','focus',f'L{center:06}','0','','no'])
    for i,r in zip(range(center-1,-1,-1),reader):self.assertEqual(r,[f'L{center:06}','upstream',f'L{i:06}',str(center-i),f'L{i+1:06}','no'])
    for i,r in zip(range(center+1,n),reader,strict=True):self.assertEqual(r,[f'L{center:06}','downstream',f'L{i:06}',str(i-center),f'L{i-1:06}','no'])
    self.assertEqual(reader.line_num,n+1)
   print('bidirectional lot trace 100000 nodes in %.3f s'%elapsed,flush=True)
   cycle=[['link','A','B'],['link','B','C'],['link','C','B'],['link','C','D'],['link','A','D'],['lot','X',''],['focus','B',''],['focus','X','']]
   cycle_out=root/'cycle.csv';self.assertEqual(run(cycle,cycle_out).returncode,0)
   with cycle_out.open(encoding='utf8',newline='') as stream:
    reader=csv.reader(stream);next(reader);q.trace_verify_rows(cycle,list(reader))
   reordered=root/'cycle-reordered.csv';self.assertEqual(run(list(reversed(cycle))+[['link','A','B']],reordered).returncode,0);self.assertEqual(cycle_out.read_bytes(),reordered.read_bytes())
   dense=[['link',f'N{i}',f'N{j}'] for i in range(160) for j in range(160) if i!=j]+[['focus',f'N{i}',''] for i in range(100)]
   output=root/'dense.csv';res=run(dense,output);self.assertNotEqual(res.returncode,0);self.assertFalse(output.exists());self.assertIn(b'trace exploration budget',res.stderr)
   many=[['link',f'T{i}',f'T{i+1}'] for i in range(999)]+[['focus',f'T{i}',''] for i in range(201)]
   too_many=root/'too-many-results.csv';res=run(many,too_many);self.assertNotEqual(res.returncode,0);self.assertFalse(too_many.exists());self.assertIn(b'maximum 200000 output rows',res.stderr)
   bad=root/'oversized.csv';self.assertNotEqual(run(chain+[['lot','EXTRA','']],bad).returncode,0);self.assertFalse(bad.exists())
 def test_customer_pack_output_validation_preserves_calculated_negative_numbers(self):
  import csv,subprocess,sys,tempfile
  from pathlib import Path
  # Exercise the new safety boundary using an intentionally synthetic engine
  # containing a generated output cell, not a customer's existing archive.
  name='LOGISTICS-DORMANT-STOCK';h,c,f,e,b=q.contract_definition(name)
  source=q.customer_pack_source(q.utilities.source(h,c,b))
  marker='    if len(out)>200000:'
  self.assertEqual(source.count(marker),1)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=root/'app.py';src=root/'sample.csv';src.write_text(h+'\n'+f,encoding='utf8')
   for idx,(value,ok) in enumerate(((-7,True),('-7.25',True),('=1+1',False),('  @SUM(1)',False),('a\x7fb',False))):
    body='    out=[[ '+repr(value)+' ]]\n'+marker
    app.write_text(source.replace(marker,body),encoding='utf8');dest=root/f'out{idx}.csv'
    result=subprocess.run([sys.executable,'-I',str(app),str(src),str(dest)],capture_output=True,timeout=20)
    self.assertEqual(result.returncode==0,ok);self.assertEqual(dest.exists(),ok)
    if ok:
     with dest.open(encoding='utf8',newline='') as stream:self.assertEqual(list(csv.reader(stream))[-1],[str(value)])
   app.write_text(source.replace(marker,'    out=[[1]]*200001\n'+marker),encoding='utf8');dest=root/'too-many.csv'
   self.assertNotEqual(subprocess.run([sys.executable,'-I',str(app),str(src),str(dest)],capture_output=True,timeout=20).returncode,0);self.assertFalse(dest.exists())

 def test_promotion_plan_bounded_integer_exactness(self):
  import csv,random,subprocess,sys,tempfile,time
  from pathlib import Path
  name='ECOM-PROMOTION-MARGIN';p=q.PROFILES[name];h,c,f,e,b=q.contract_definition(name)
  self.assertEqual(q.revision_scope(name,p,'legacy-safe2'),(5000,5000,12))
  self.assertEqual(q.revision_scope(name,p,'legacy-pro3'),(5000,5000,17))
  script=q.promotion_plan_source(q.modern_pack_source(q.utilities.source(h,c,b)))
  rng=random.Random(137)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);app=root/'plan.py';app.write_text(script,encoding='utf8');src=root/'source.csv';out=root/'out.csv'
   rows=[]
   for i in range(100000):
    g=rng.randrange(10**12+1);discount=rng.randrange(g+1);fees=rng.randrange(10**12+1);cost=rng.randrange(10**12+1);target=rng.choice([0,1,2500,9999,10000,rng.randrange(10001)])
    if i%7==0:g,discount,fees,cost,target=100,100,0,0,10000
    if i%11==0:g,discount,fees,cost,target=0,0,0,0,0
    rate=rng.choice([0,300,9999,10000,rng.randrange(10001)])
    rows.append([f'P{i:06}',g,discount,fees,cost,target,rate,'EUR'])
   with src.open('w',encoding='utf8',newline='') as stream:csv.writer(stream).writerows([q.PLAN_INPUT.split(',')]+rows)
   start=time.perf_counter();subprocess.run([sys.executable,'-I',str(app),str(src),str(out)],check=True,capture_output=True,timeout=60)
   elapsed=time.perf_counter()-start
   with out.open(encoding='utf8',newline='') as stream:
    reader=csv.reader(stream);self.assertEqual(next(reader),q.PLAN_COLUMNS.split(','))
    for (offer,g,d,fees,cost,t,rate,currency),result in zip(rows,reader,strict=True):
     self.assertEqual(result[0],offer);self.assertEqual(result[3],str(d));self.assertEqual(result[6],str(t));self.assertEqual(result[7],str(rate));self.assertEqual(result[8],currency)
     if result[-1]=='target_unreachable':
      self.assertTrue(g==0 or (g-fees-cost)*10000<(t+rate)*g);self.assertEqual(result[2],'');continue
     net,cap,extra,reduction=map(int,(result[1],result[2],result[4],result[5]));self.assertEqual(net,g-cap);self.assertGreater(net,0)
     self.assertGreaterEqual((net-fees-cost)*10000,(t+rate)*net)
     self.assertTrue(net==1 or (net-1-fees-cost)*10000<(t+rate)*(net-1))
     self.assertEqual(extra,max(0,cap-d));self.assertEqual(reduction,max(0,d-cap));self.assertEqual(result[-1],'reduce_discount' if reduction else 'within_target')
   print('promotion plan 100000 exact boundaries in %.3f s'%elapsed,flush=True)

 def test_carton_index_matches_original_with_small_and_large_categories(self):
  import csv,random,subprocess,sys,tempfile
  from pathlib import Path
  name='LOGISTICS-CARTON-DIMENSION-MATCH';h,c,f,e,body=q.contract_definition(name)
  source=q.utilities.source(h,c,body);optimized=q.optimized_carton_source(source)
  rng=random.Random(437)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);original=root/'original.py';candidate=root/'candidate.py'
   original.write_text(source,encoding='utf8');candidate.write_text(optimized,encoding='utf8')
   rows=[]
   for category,n in [('A',1),('B',15),('C',16),('D',500)]:
    for i in range(n):rows.append(['carton',category+f'{i:04d}',category,*[rng.randint(2,30) for _ in range(3)],rng.randint(10,100)])
   for i in range(4000):rows.append(['item',f'I{i:05d}',rng.choice(['A','B','C','D','missing']),*[rng.randint(1,35) for _ in range(3)],rng.randint(1,110)])
   def write(path,values):
    with path.open('w',encoding='utf8',newline='') as fp:csv.writer(fp).writerows([h.split(',')]+values)
   src=root/'input.csv';write(src,rows);outputs=[]
   for script in (original,candidate):
    out=root/(script.stem+'.csv');subprocess.run([sys.executable,'-I',str(script),str(src),str(out)],check=True,capture_output=True,timeout=60)
    outputs.append(out.read_bytes())
   self.assertEqual(*outputs)
   for i,invalid in enumerate(([rows[0],rows[0]],[['carton',f'B{i:04d}','X',10,10,10,100] for i in range(501)])):
    bad=root/f'bad{i}.csv';out=root/f'bad{i}-out.csv';write(bad,invalid)
    self.assertNotEqual(subprocess.run([sys.executable,'-I',str(candidate),str(bad),str(out)],capture_output=True,timeout=30).returncode,0)
    self.assertFalse(out.exists())

 def test_dynamic_contract_identity_requires_exact_approved_database_row(self):
  import tempfile,sqlite3,json,titan_innovation
  from pathlib import Path
  name='DYNAMIC-AUDIT-DATE-REFERENCE';p=q.PROFILES[name];spec=p['contract']
  self.assertEqual(q.dynamic.canonical_id(spec),p['sku'].removeprefix('FLUX-PY-INNOV-'))
  with self.assertRaises(ValueError):q.contract_definition(name,{'kind':'audit','checks':['required','unique']})
  with tempfile.TemporaryDirectory() as d:
   root=Path(d).resolve();db=sqlite3.connect(root/'titan-queue.db');titan_innovation.init(db)
   key=p['sku'].removeprefix('FLUX-PY-INNOV-').lower()
   db.execute("INSERT INTO innovation_needs(id,contract,evidence,status) VALUES(?,?,?,'design_approved')",(key,json.dumps(spec),'synthetic'))
   db.commit();self.assertEqual(q.dynamic.approved_spec(root,p),spec)
   db.execute("UPDATE innovation_needs SET contract=? WHERE id=?",(json.dumps({'kind':'audit','checks':['required','unique']}),key));db.commit()
   with self.assertRaises(ValueError):q.dynamic.approved_spec(root,p)
   db.close()
 def test_fair_ratio_and_fallback(self):
  import tempfile,heritage_extended as ext
  from pathlib import Path
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   with patch.object(ext,'run_fair',return_value=True) as e,patch.object(q,'tick',return_value=True) as t:
    for _ in range(6):self.assertTrue(q.run_fair(root,root,{},None,None))
    self.assertEqual(e.call_count,4);self.assertEqual(t.call_count,2)
    e.return_value=False;self.assertTrue(q.run_fair(root,root,{},None,None));self.assertEqual(t.call_count,3)
 def test_catalogue_keeps_original_sha_and_existing_price(self):
  name='STOCK-MOVEMENT-LEDGER';p=q.PROFILES[name];sku=p['sku'];original=p['archive_sha256'];candidate='a'*64
  existing={'sku':sku,'sha256':original,'title':'old product','status':'fixture_tested','payment_enabled':False,'price_cents':2900}
  receipt=[name,sku,original,candidate,p['input_rows'],p['output_rows'],123,10]
  with patch.object(q,'verified_receipts',return_value=[receipt]):
   new=q.attach_revisions([existing],None)[0];self.assertEqual(new['sha256'],original);self.assertEqual(new['qualified_revision']['candidate_sha256'],candidate)
   result,_=factory.merge_public_feed({'products':[existing]},{'products':[new]});row=result['products'][0]
   self.assertEqual(row['price_cents'],2900);self.assertEqual(row['sha256'],original);self.assertNotIn('qualified_revision',row);self.assertFalse(row['payment_enabled'])
   forged={**new,'qualified_revision':{**new['qualified_revision'],'original_sha256':'b'*64}}
   self.assertEqual(factory.merge_public_feed({'products':[existing]},{'products':[forged]})[0]['products'],[existing])
   live={**existing,'payment_enabled':True};self.assertEqual(q.attach_revisions([live],None),[live])
 def test_schedule_rank_randomized_byte_parity_and_bounds(self):
  import csv,random,subprocess,sys,tempfile
  from datetime import date,timedelta
  from pathlib import Path
  name='TRANSLATION-REVERSE-WORKDAY-SCHEDULE';h,c,f,e,body=q.contract_definition(name)
  source=q.utilities.source(h,c,body);optimized=q.optimized_schedule_source(source);rng=random.Random(437)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);original=root/'original.py';candidate=root/'candidate.py'
   original.write_text(source,encoding='utf8');candidate.write_text(optimized,encoding='utf8');rows=[]
   for i in range(400):
    project=f'P{i:04d}';due=date(2028,2,29)+timedelta(days=rng.randrange(-1000,1000));n=rng.randint(1,8)
    for j in range(1,n+1):rows.append([project,'phase',j,f'P{j}',rng.randint(1,365),due.isoformat(),''])
    for offset in rng.sample(range(900),25):rows.append([project,'closed','','','',due.isoformat(),(due-timedelta(days=offset)).isoformat()])
   rng.shuffle(rows);src=root/'input.csv'
   with src.open('w',encoding='utf8',newline='') as fp:csv.writer(fp).writerows([h.split(',')]+rows)
   outputs=[]
   for script in (original,candidate):
    out=root/(script.stem+'.csv');subprocess.run([sys.executable,'-I',str(script),str(src),str(out)],check=True,capture_output=True,timeout=60)
    outputs.append(out.read_bytes())
   self.assertEqual(*outputs)
   # Calendar underflow must be rejected, with no partial output.
   bad=root/'bad.csv';target=root/'bad-out.csv'
   with bad.open('w',encoding='utf8',newline='') as fp:csv.writer(fp).writerows([h.split(','),['P','phase',1,'P1',2,'0001-01-01','']])
   self.assertNotEqual(subprocess.run([sys.executable,'-I',str(candidate),str(bad),str(target)],capture_output=True,timeout=30).returncode,0)
   self.assertFalse(target.exists())

 def test_shipping_revision_scope_and_public_identity(self):
  name='SHIPMENT-WEIGHT-BINNING';p=q.PROFILES[name];sku=p['sku'];original=p['archive_sha256']
  self.assertEqual(q.revision_scope(name,p,'legacy-safe2'),(5000,5000,10))
  self.assertEqual(q.revision_scope(name,p,'legacy-fast3'),(25000,25000,10))
  self.assertIsNone(q.revision_scope(name,p,'../../bad'))
  existing={'sku':sku,'sha256':original,'title':'existing','status':'fixture_tested','payment_enabled':False,'price_cents':2900}
  for version,n in (('legacy-safe2',5000),('legacy-fast3',25000)):
   receipt=[name,sku,original,'a'*64,n,n,123,10]
   with patch.object(q,'verified_receipts',return_value=[receipt]):
    revised=q.attach_revisions([existing],None)[0]
    self.assertEqual(revised['qualified_revision']['version'],version)
    self.assertTrue(q.valid_revision(sku,original,revised['qualified_revision']))
    self.assertFalse(q.valid_revision(sku,original,{**revised['qualified_revision'],'version':'legacy-fast3' if version=='legacy-safe2' else 'legacy-safe2'}))
    merged,_=factory.merge_public_feed({'products':[existing]},{'products':[revised]})
    self.assertEqual(merged['products'],[existing])

 def test_shipping_segment_tree_randomized_byte_parity(self):
  import csv,random,subprocess,sys,tempfile
  from pathlib import Path
  name='SHIPMENT-WEIGHT-BINNING';h,c,f,e,body=q.contract_definition(name)
  source=q.hardened(q.utilities.source(h,c,body));optimized=q.optimized_shipping_source(source)
  rng=random.Random(437)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);original=root/'original.py';candidate=root/'candidate.py'
   original.write_text(source,encoding='utf8');candidate.write_text(optimized,encoding='utf8')
   rows=[]
   for category,n in [('A',1),('B',31),('C',32),('D',4000)]:
    for i in range(n):rows.append([category,category+f'{i:05d}',rng.randint(1,1000),1000])
   src=root/'input.csv'
   with src.open('w',encoding='utf8',newline='') as fp:csv.writer(fp).writerows([h.split(',')]+rows)
   outputs=[]
   for script in (original,candidate):
    out=root/(script.stem+'.csv');subprocess.run([sys.executable,'-I',str(script),str(src),str(out)],check=True,capture_output=True,timeout=60)
    outputs.append(out.read_bytes())
   self.assertEqual(*outputs)


 def test_bom_topological_parity_and_rejection(self):
  import csv,random,subprocess,sys,tempfile
  from pathlib import Path
  name='MULTILEVEL-BOM-EXPLOSION';p=q.PROFILES[name];h,c,f,e,body=q.contract_definition(name)
  source=q.hardened(q.utilities.source(h,c,body));optimized=q.optimized_bom_source(source)
  self.assertEqual(q.revision_scope(name,p,'legacy-safe2'),(5000,1000,10))
  self.assertEqual(q.revision_scope(name,p,'legacy-fast3'),(20000,6000,10))
  rng=random.Random(222);rows=[]
  for i in range(120):
   k=f'P{i}';n=rng.randrange(2,30);leaves=rng.randrange(1,20)
   rows.extend([[k,k,f'{k}N{j}',rng.randrange(1,10),3] for j in range(n)])
   for j in range(n):
    rows.append([k,f'{k}N{j}',f'{k}L{rng.randrange(leaves)}',rng.randrange(1,10),3])
    if j+1<n:rows.append([k,f'{k}N{j}',f'{k}N{j+1}',rng.randrange(1,10),3])
  rng.shuffle(rows)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);original=root/'original.py';candidate=root/'candidate.py'
   original.write_text(source,encoding='utf8');candidate.write_text(optimized,encoding='utf8')
   def run(script,values,label):
    src=root/(label+'-input.csv');dst=root/(label+'-output.csv')
    with src.open('w',encoding='utf8',newline='') as fp:csv.writer(fp).writerows([h.split(',')]+values)
    r=subprocess.run([sys.executable,'-I',str(script),str(src),str(dst)],capture_output=True,timeout=60)
    if r.returncode:
     self.assertFalse(dst.exists());return None
    return dst.read_bytes()
   a=run(original,rows,'original');b=run(candidate,rows,'candidate')
   self.assertIsNotNone(a);self.assertEqual(a,b)
   for i,invalid in enumerate((
    [['P','P','A',1,1],['P','A','P',1,1]],
    [['P','P','A',1,1],['P','X','Y',1,1]],
    [['P','P','A',1,1],['P','P','A',1,1]],
    [['P','P','N0',1,1]]+[['P',f'N{j}',f'N{j+1}',1,1] for j in range(101)],
   )):
    self.assertIsNone(run(original,invalid,f'old-{i}'))
    self.assertIsNone(run(candidate,invalid,f'new-{i}'))

 @unittest.skipUnless(os.name=='nt','Windows private physical path handling')
 def test_windows_shipping_preserves_prior_version_and_recovers(self):
  import tempfile,sqlite3,json,titan_innovation
  from pathlib import Path
  name='SHIPMENT-WEIGHT-BINNING';p=q.PROFILES[name];raw=fixture(name);profile={**p,'archive_sha256':q.recovery.sha(raw)}
  with tempfile.TemporaryDirectory() as d:
   root=Path(d).resolve();state=root/'data';utilities=state/'output'/'utilities';utilities.mkdir(parents=True)
   source=utilities/(p['sku']+'.zip');source.write_bytes(raw)
   db=sqlite3.connect(state/'titan-queue.db');titan_innovation.init(db)
   db.execute("INSERT INTO innovation_needs(id,contract,evidence,status) VALUES(?,?,?,'design_approved')",(p['sku'].removeprefix('FLUX-PY-INNOV-').lower(),json.dumps({'kind':'curated','workflow':name}),'synthetic existing test'));db.commit();db.close()
   old_profile={k:v for k,v in profile.items() if k not in ('revision','optimized','previous_input_rows','previous_output_rows')};old_profile.update(input_rows=5000,output_rows=5000)
   with patch.object(q,'PROFILES',{name:old_profile}):old=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate)
   with patch.object(q,'PROFILES',{name:profile}),patch.object(q.control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(q.control,'resource_snapshot',return_value={'available_memory_bytes':4*q.control.GIB,'disk_free_bytes':4*q.control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
    oldpath=q.keys.private_path(root/'private'/'legacy-titan-revisions'/(p['sku']+'-legacy-safe2.zip'));q.keys.secure_create(oldpath,old)
    prior={'status':'technical_passed','sku':p['sku'],'original_sha256':profile['archive_sha256'],'candidate_sha256':q.recovery.sha(old),'input_rows':5000,'expected_rows':5000,'checks':10,'runtime_ms':123,'windows':True,'payment_enabled':False,'updated_at':1}
    q.control.atomic_json(state/'legacy-titan-qualification.json',{'revision':1,'products':{name:prior}})
    self.assertEqual(q.verified_receipts(state)[0][4],5000)
    self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
    active=q.records(state)[name];self.assertEqual(active['candidate_revision'],'legacy-fast3')
    self.assertEqual(active['previous_revision'],prior)
    self.assertEqual(q.verified_receipts(state)[0][4],25000)
    newpath=oldpath.with_name(p['sku']+'-legacy-fast3.zip');self.assertEqual(oldpath.read_bytes(),old);self.assertEqual(source.read_bytes(),raw)
    newpath.write_bytes(b'changed');self.assertEqual(q.verified_receipts(state)[0][4],5000)
    self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
    self.assertEqual(q.records(state)[name]['upgrade_attempt']['revision'],'legacy-fast3')
    self.assertEqual(q.verified_receipts(state)[0][4],5000)
    self.assertEqual(newpath.read_bytes(),b'changed');self.assertEqual(oldpath.read_bytes(),old)

 @unittest.skipUnless(os.name=='nt','Windows private physical path handling')
 def test_windows_original_exact_provenance_no_clobber(self):
  import tempfile,sqlite3,json,titan_innovation
  from pathlib import Path
  name='STOCK-MOVEMENT-LEDGER';p=q.PROFILES[name];raw=fixture(name);profile={**p,'archive_sha256':q.recovery.sha(raw)}
  with tempfile.TemporaryDirectory() as d:
   root=Path(d).resolve();state=root/'data';utilities=state/'output'/'utilities';utilities.mkdir(parents=True);source=utilities/(p['sku']+'.zip');source.write_bytes(raw)
   db=sqlite3.connect(state/'titan-queue.db');titan_innovation.init(db);db.execute("INSERT INTO innovation_needs(id,contract,evidence,status) VALUES(?,?,?,'design_approved')",(p['sku'].removeprefix('FLUX-PY-INNOV-').lower(),json.dumps({'kind':'curated','workflow':name}),'synthetic existing test'));db.commit();db.close()
   with patch.object(q,'PROFILES',{name:profile}),patch.object(q.control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(q.control,'resource_snapshot',return_value={'available_memory_bytes':4*q.control.GIB,'disk_free_bytes':4*q.control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
    self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate));r=q.records(state)[name];self.assertEqual(r['status'],'technical_passed');self.assertTrue(r['windows']);out=root/'private'/'legacy-titan-revisions'/(p['sku']+'-legacy-safe2.zip');self.assertEqual(q.recovery.sha(out.read_bytes()),r['candidate_sha256']);self.assertEqual(source.read_bytes(),raw)
    self.assertEqual(q.snapshot(state,r['updated_at'])['passed'],1);self.assertFalse(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
    out.write_bytes(b'changed');self.assertEqual(q.snapshot(state,r['updated_at'])['passed'],0);self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate));self.assertEqual(out.read_bytes(),b'changed');self.assertEqual(q.records(state)[name]['status'],'review_required')
 @unittest.skipUnless(os.name=='nt','Windows private physical path handling')
 def test_windows_customer_pack_enqueues_exact_private_revision(self):
  import tempfile,sqlite3,json,titan_innovation
  from pathlib import Path
  name='LOGISTICS-DORMANT-STOCK';p=q.PROFILES[name];raw=fixture(name);profile={**p,'archive_sha256':q.recovery.sha(raw)}
  with tempfile.TemporaryDirectory() as d:
   root=Path(d).resolve();state=root/'data';utilities=state/'output'/'utilities';utilities.mkdir(parents=True);source=utilities/(p['sku']+'.zip');source.write_bytes(raw)
   db=sqlite3.connect(state/'titan-queue.db');titan_innovation.init(db)
   db.execute("INSERT INTO innovation_needs(id,contract,evidence,status) VALUES(?,?,?,'design_approved')",(p['sku'].removeprefix('FLUX-PY-INNOV-').lower(),json.dumps({'kind':'curated','workflow':name}),'synthetic existing test'));db.commit();db.close()
   private=root/'private'/'commerce-staging'
   with patch.object(q,'PROFILES',{name:profile}),patch.object(q.control,'private_staging_root',return_value=(private,'test')),patch.object(q.control,'resource_snapshot',return_value={'available_memory_bytes':4*q.control.GIB,'disk_free_bytes':4*q.control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
    self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
    result=q.records(state)[name];self.assertEqual(result['checks'],14);self.assertFalse(result['payment_enabled'])
    candidate=q.private_encryption_candidates(state,private)
    self.assertEqual(len(candidate),1);self.assertEqual(candidate[0][:3],(p['sku'],'legacy-safe2',result['candidate_sha256']))
    with zipfile.ZipFile(candidate[0][3]) as z:self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(z.namelist()))
    self.assertEqual(source.read_bytes(),raw);self.assertFalse(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
    candidate[0][3].write_bytes(b'changed');self.assertEqual(q.private_encryption_candidates(state,private),[])

 def test_new_stress_proven_product_enters_existing_private_pack_lane(self):
  self._assert_new_stress_proven_product_enters_private_pack('WOOD-LINEAR-CUT-PLAN-EXACT','cut_exact',85,111)
 def test_lot_cost_stress_proven_product_enters_existing_private_pack_lane(self):
  self._assert_new_stress_proven_product_enters_private_pack('LOGISTICS-EXACT-LOT-COST-PLAN','lot_cost_exact',3025,3025)

 def test_dynamic_workshop_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('WORKSHOP-EXACT-WEIGHTED-TARDINESS','workshop_exact',70,75)
 def test_dynamic_rental_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('RENTAL-EXACT-ASSET-ASSIGNMENT','rental_exact',8400,205)
 def test_dynamic_payment_subset_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET','payment_subset_exact',625,115)
 def test_dynamic_process_alignment_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('QUALITY-EXACT-PROCESS-ALIGNMENT','process_alignment_exact',4981,4975)
 def test_dynamic_print_strip_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('PRINT-EXACT-STRIP-IMPOSITION','print_strip_exact',1250,1250)
 def test_dynamic_support_sla_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('SUPPORT-EXACT-BUSINESS-SLA','support_sla_exact',756,250)
 def test_dynamic_shift_oee_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('MANUFACTURING-EXACT-SHIFT-OEE','shift_oee_exact',5000,1250)
 def test_dynamic_event_room_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('EVENT-EXACT-ROOM-POOL','event_room_exact',5000,5000)
 def test_dynamic_supplier_tiers_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('PROCUREMENT-EXACT-SUPPLIER-TIERS','supplier_tiers_exact',1536,640)
 def test_dynamic_energy_peak_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('ENERGY-EXACT-ROLLING-PEAK','energy_peak_exact',5000,1250)
 def test_dynamic_pchart_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('QUALITY-EXACT-PCHART-REVIEW','pchart_exact',5000,1000)
 def test_dynamic_menu_purchase_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('CATERING-EXACT-MENU-PURCHASE','menu_purchase_exact',5000,1000)
 def test_dynamic_contact_queue_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('CONTACT-CENTER-QUEUE-STAFFING','contact_queue_staff',5000,5000)
 def test_dynamic_fleet_energy_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('FLEET-EXACT-ENERGY-ALLOCATION','fleet_energy_exact',1250,1939)
 def test_dynamic_sparse_demand_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('SUPPLY-INTERMITTENT-DEMAND-BACKTEST','sparse_demand',5000,200)
 def test_dynamic_km_reliability_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY','km_reliability',5000,900)
 def test_dynamic_label_review_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('PROCUREMENT-EXACT-LABEL-REVIEW','label_review',5000,2500)
 def test_dynamic_attribute_agreement_pack(self):
  self._assert_new_stress_proven_product_enters_private_pack('QUALITY-EXACT-ATTRIBUTE-AGREEMENT','attribute_agreement',5000,1400)
 def _assert_new_stress_proven_product_enters_private_pack(self,name,short,input_rows,output_rows):
  import tempfile,sqlite3,json,titan_innovation,titan_design,titan_build,titan_discovery
  from pathlib import Path
  from contextlib import closing
  definition=next(x for x in q.pilot.PRODUCT_PROFILES if x[1]==name);sku='FLUX-PY-INNOV-'+definition[2];static=dict(q.PROFILES)
  cut=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]==name);self.assertEqual(len(cut),1)
  with tempfile.TemporaryDirectory() as d:
   root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging';resources={'available_memory_bytes':4*q.control.GIB,'disk_free_bytes':10*q.control.GIB,'cpu_count':4,'load_per_cpu':0.1}
   with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(q.utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',cut),patch.object(q.control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
    self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1);self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
    self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1);self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=q.utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
    titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
    with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(q.pilot,'qualify_one_product'):factory.cycle(publish=False)
    self.assertNotIn(name,q.profiles_for_state(state));q.pilot.qualify_one_product(state,q.control.defaults());self.assertNotIn(name,q.profiles_for_state(state));q.pilot.qualify_one_product(state,q.control.defaults())
    source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes();digest=q.recovery.sha(raw)
    if os.name!='nt':
     # Linux fixture proofs are never accepted as Windows customer packs.
     self.assertNotIn(name,q.profiles_for_state(state))
     for path in (state/'product-qualification.json',state/'product-stress.json'):
      doc=json.loads(path.read_bytes());doc['products'][short]['windows']=True;q.control.atomic_json(path,doc) # test-only Windows receipt simulation
    profile=q.profiles_for_state(state)[name];self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(digest,input_rows,output_rows));self.assertEqual(q.PROFILES,static)
    candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,profile=profile);proof=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,profile=profile)
    self.assertEqual(proof['checks'],14);self.assertFalse(proof['payment_enabled'])
    with zipfile.ZipFile(io.BytesIO(candidate)) as z:self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(z.namelist()))
    if os.name=='nt':
     with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
      self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate));result=q.records(state)[name]
      self.assertEqual(result['checks'],14);self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
      packages=q.private_encryption_candidates(state,private);self.assertEqual(len(packages),1);self.assertEqual(packages[0][:3],(sku,'legacy-safe2',result['candidate_sha256']))
      # Dynamic proof cannot relax the public admission gate.
      row={'sku':sku,'sha256':digest,'status':'fixture_tested','payment_enabled':False};self.assertEqual(q.attach_revisions([row],state),[row]);self.assertFalse(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
    self.assertEqual(source.read_bytes(),raw)
    doc=json.loads((state/'product-stress.json').read_bytes());doc['products'][short]['sha256']='f'*64;q.control.atomic_json(state/'product-stress.json',doc)
    self.assertNotIn(name,q.profiles_for_state(state))
    if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

if __name__=='__main__':unittest.main()
