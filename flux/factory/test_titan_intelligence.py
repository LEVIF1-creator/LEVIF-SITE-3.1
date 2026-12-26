import unittest,tempfile,csv,subprocess,sys
from pathlib import Path
from titan_intelligence import compile_rule
from build_utilities import source

class CompilerTests(unittest.TestCase):
    def test_boundaries(self):
        expected={"gt":["B"],"lt":["C"],"ge":["A","B"],"le":["A","C"],"eq":["A"]}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for op,ids in expected.items():
                with self.subTest(op=op):
                    h,c,_,_,body=compile_rule(dict(identifier="item",actual="actual",threshold="limit",operator=op))
                    (root/"app.py").write_text(source(h,c,body),encoding="utf8")
                    (root/"input.csv").write_text(h+"\nA,5,5\nB,6,5\nC,4,5\n",encoding="utf8")
                    dest=root/(op+".csv")
                    subprocess.run([sys.executable,str(root/"app.py"),str(root/"input.csv"),str(dest)],check=True,timeout=20,capture_output=True)
                    with dest.open(encoding="utf8",newline="") as f:self.assertEqual([r["item"] for r in csv.DictReader(f)],ids)
    def test_reject_injection(self):
        with self.assertRaises(ValueError):compile_rule(dict(identifier="x;bad()",actual="a",threshold="b",operator="gt"))
    def test_reject_operator(self):
        with self.assertRaises(ValueError):compile_rule(dict(identifier="x",actual="a",threshold="b",operator="exec"))

    def test_pipeline_all_topologies_independent_oracle(self):
        import itertools,random
        from titan_intelligence import compile_pipeline,pipeline_reference,PIPELINE_ORDER
        rng=random.Random(741)
        rows=[(str(n),str(n%4),rng.randrange(10),5) for n in range(24)]
        rows.append(rows[0])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for mask in itertools.product((False,True),repeat=4):
                stages=[s for s in PIPELINE_ORDER if s=="aggregate" or mask[("unique","share","alert","rank").index(s)]]
                if not any(s in stages for s in ("unique","share","rank")):continue
                with self.subTest(stages=stages):
                    h,c,_,_,body=compile_pipeline({"stages":stages})
                    (root/"app.py").write_text(source(h,c,body),encoding="utf8")
                    (root/"input.csv").write_text(h+"\n"+"".join(",".join(map(str,row))+"\n" for row in reversed(rows)),encoding="utf8")
                    dest=root/"result.csv"
                    subprocess.run([sys.executable,str(root/"app.py"),str(root/"input.csv"),str(dest)],check=True,timeout=20,capture_output=True)
                    with dest.open(encoding="utf8",newline="") as file:self.assertEqual(list(csv.reader(file)),[c.split(",")]+pipeline_reference(stages,rows))
                    dest.unlink()

    def test_pipeline_rejects_noncanonical_and_conflicting_rows(self):
        from titan_intelligence import compile_pipeline
        for stages in (["aggregate"],["rank","aggregate"],["aggregate","rank","rank"],["aggregate","exec"],["aggregate","alert"]):
            with self.assertRaises(ValueError):compile_pipeline({"stages":stages})
        h,c,_,_,body=compile_pipeline({"stages":["unique","aggregate","rank"]})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"app.py").write_text(source(h,c,body),encoding="utf8")
            (root/"input.csv").write_text(h+"\nA,G,1,5\nA,G,2,5\n",encoding="utf8")
            dest=root/"result.csv"
            p=subprocess.run([sys.executable,str(root/"app.py"),str(root/"input.csv"),str(dest)],timeout=20,capture_output=True)
            self.assertNotEqual(p.returncode,0)
            self.assertFalse(dest.exists())

    def test_audit_exact_output_and_canonical_identity(self):
        from titan_intelligence import compile_audit
        from build_utilities import build_one
        checks=["required","numeric_range","date_order","reference_match","unique"]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            h,c,fixture,expected,body=compile_audit({"checks":checks})
            self.assertEqual(expected,[["B","required"],["B","numeric_range"],["B","date_order"],["B","reference_match"],["A","unique"],["C","numeric_range"],["C","reference_match"]])
            self.assertEqual(build_one(root,"TEST-AUDIT",(h,c,fixture,expected,body))["tests"],6)
        for invalid in (["required"],["unique","required"],["required","required"],["required","exec"]):
            with self.assertRaises(ValueError):compile_audit({"checks":invalid})

    def test_static_engine_matches_python_fixtures(self):
        import build_web,shutil,zipfile
        if not shutil.which("node"):self.skipTest("Node runtime unavailable")
        contracts=[dict(kind="rule",identifier="record",actual="units",threshold="limit",operator=op) for op in ("gt","lt","ge","le","eq")]
        contracts.extend([dict(kind="audit",checks=["required","numeric_range","date_order","reference_match","unique"]),
                          dict(kind="pipeline",stages=["unique","aggregate","share","alert","rank"])])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,contract in enumerate(contracts):
                with self.subTest(contract=contract):
                    path=root/("site-"+str(i)+".zip")
                    with zipfile.ZipFile(path,"w") as z:
                        for name,data in build_web.site_members("FLUX-PY-TEST",contract).items():z.writestr(name,data)
                    self.assertEqual(len(build_web.verify_site(path,"FLUX-PY-TEST",contract)),9)
                    with zipfile.ZipFile(path,"a") as z:z.writestr("unexpected.js","throw Error('not trusted')")
                    with self.assertRaises(ValueError):build_web.verify_site(path,"FLUX-PY-TEST",contract)

class ExactDeliveryRouteTests(unittest.TestCase):
    def test_exact_delivery_research_routes_once_without_inventing_catalogue_source(self):
        import sqlite3,titan_discovery as discovery,titan_innovation as innovation,build_utilities
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(':memory:')) as db:
            root=Path(d)
            self.assertEqual(discovery.register_researched_needs(db)['new_candidates'],21)
            self.assertEqual(discovery.register_researched_needs(db)['new_candidates'],0)
            self.assertEqual(discovery.design_source_counts(db),{'occupation_contexts':0,'other_catalogue_descriptions':0,'researched_needs':21})
            self.assertEqual(discovery.route_contracts(db)['new_contracts'],21)
            self.assertEqual(innovation.evaluate_pending(db,root)['fixture_passed'],10)
            self.assertEqual(innovation.evaluate_pending(db,root)['fixture_passed'],10)
            self.assertEqual(innovation.evaluate_pending(db,root)['fixture_passed'],1)
            self.assertEqual(innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],21)
            self.assertEqual(sorted(discovery.public_specific_occupations(db).values()),[['D1204'],['D1408'],['E1107'],['E1308'],['G1602'],['H1403'],['H1502'],['H1502'],['H1502'],['H1502'],['H2206'],['H2502'],['I1102'],['I1103'],['I1401'],['M1101'],['M1101'],['M1203'],['N1303'],['N1303'],['N4105']])
            self.assertEqual(discovery.route_contracts(db)['new_contracts'],0)

    def test_exact_delivery_coverage_and_return_against_exhaustive_oracle(self):
        import itertools,random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['DELIVERY-EXACT-TIME-WINDOW-ROUTE']
        rng=random.Random(2741)
        def fixture(route,n,broad=False):
            jobs=[f'J{i}' for i in range(n)];nodes=['D']+jobs
            windows={j:(0,1440,1) if broad else (rng.randrange(0,40),rng.randrange(55,121),rng.randrange(1,16)) for j in jobs}
            matrix={(a,b):rng.randrange(0,30) for a in nodes for b in nodes if a!=b}
            rows=[[route,'shift','D','',0,1440 if broad else 115,'']]
            for j,(a,b,d) in windows.items():rows.append([route,'stop',j,'',a,b,d])
            for (a,b),d in matrix.items():rows.append([route,'leg',a,b,'','',d])
            return rows,jobs,windows,matrix,1440 if broad else 115
        def exhaustive(jobs,w,m,end):
            best=(0,0)
            for k in range(1,len(jobs)+1):
                for order in itertools.permutations(jobs,k):
                    now=0;last='D'
                    for j in order:
                        a,b,d=w[j];now=max(now+m[last,j],a)+d
                        if now>b or now>end:break
                        last=j
                    else:
                        back=now+m[last,'D']
                        if back<=end:best=min(best,(-k,back))
            return best
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            allrows=[];cases={}
            for i in range(40):
                route=f'R{i}';rows,jobs,w,m,end=fixture(route,1+i%7)
                allrows.extend(rows);cases[route]=(jobs,w,m,end,exhaustive(jobs,w,m,end))
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(h.split(','));writer.writerows(rows)
                p=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=35)
                if not ok:
                    self.assertNotEqual(p.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            rng.shuffle(allrows)
            result=run(allrows,'oracle')
            byroute={r:[x for x in result if x['route_id']==r] for r in cases}
            self.assertEqual(set(x['route_id'] for x in result),set(cases))
            for route,(jobs,w,m,end,expected) in cases.items():
                rows=byroute[route];served=[x for x in rows if x['status']=='scheduled']
                omitted=[x['location'] for x in rows if x['status']=='not_scheduled']
                self.assertEqual(sorted([x['location'] for x in served]+omitted),sorted(jobs));now=0;last='D'
                for idx,x in enumerate(served,1):
                    job=x['location'];a,b,d=w[job];arrival=now+m[last,job];begin=max(arrival,a);finish=begin+d
                    self.assertEqual([int(x[k]) for k in ('sequence','travel_minutes','arrival_minute','service_start','service_end','waiting_minutes')],[idx,m[last,job],arrival,begin,finish,begin-arrival])
                    self.assertLessEqual(finish,b);now=finish;last=job
                back=now+(m[last,'D'] if last!='D' else 0)
                final=[x for x in rows if x['status'] in ('complete_return','partial_return')]
                self.assertEqual(len(final),1);self.assertEqual(int(final[0]['arrival_minute']),back)
                self.assertLessEqual(back,end);self.assertEqual((-len(served),back),expected)
                self.assertEqual(final[0]['status'],'partial_return' if omitted else 'complete_return')
            rng.shuffle(allrows);self.assertEqual(run(allrows,'reordered'),result)
            rows,*_=fixture('MAX',12,True)
            start=time.perf_counter();maxresult=run(rows,'maximum')
            self.assertEqual(sum(r['status']=='scheduled' for r in maxresult),12)
            print('Exact route 12 stops, local wall milliseconds',round((time.perf_counter()-start)*1000),flush=True)
            run(rows[:-1],'missing-directed-leg',False)
            run(rows+[rows[-1]],'duplicate-leg',False)
            bad=[row[:] for row in rows];bad[1][2]='=2+2';run(bad,'unsafe-identity',False)
            too_many,*_=fixture('BIG',13,True);run(too_many,'oversized-route',False)
            invalid=[row[:] for row in rows];invalid[1][5]=invalid[1][4];run(invalid,'invalid-window',False)
            invalid=[row[:] for row in rows];invalid[-1][-1]='-1';run(invalid,'negative-travel',False)
            # A fully impossible shift must be represented explicitly, not error
            # or silently return an empty success.
            impossible=[['Z','shift','D','',0,10,''],['Z','stop','J','',40,50,5],['Z','leg','D','J','','',1],['Z','leg','J','D','','',1]]
            r=run(impossible,'impossible');self.assertEqual([x['status'] for x in r],['partial_return','not_scheduled'])

if __name__=="__main__":unittest.main()

class ExactLinearCutTests(unittest.TestCase):
    def test_exact_linear_cut_against_independent_partitions(self):
        import random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['WOOD-LINEAR-CUT-PLAN-EXACT'];rng=random.Random(631)
        def oracle(weights,capacity):
            # Enumerate assignments to unordered bins, unlike implementation's subset-order DP.
            weights=sorted(weights,reverse=True);best=len(weights)
            if not weights:return 0
            def visit(i,loads):
                nonlocal best
                if i==len(weights):best=min(best,len(loads));return
                if len(loads)>=best:return
                seen=set()
                for j,load in enumerate(loads):
                    if load in seen or load+weights[i]>capacity:continue
                    seen.add(load);loads[j]+=weights[i];visit(i+1,loads);loads[j]-=weights[i]
                visit(i+1,loads+[weights[i]])
            visit(0,[]);return best
        def fixture(batch,n):
            stock=rng.randrange(150,301);kerf=rng.randrange(0,6);trim=rng.randrange(0,10);pieces={f'P{i:02d}':rng.randrange(1,stock+30) for i in range(n)}
            return [[batch,'stock','S',stock,kerf,trim]]+[[batch,'piece',key,size,'',''] for key,size in pieces.items()],stock,kerf,trim,pieces
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            for wave in range(3):
                allrows=[];cases={}
                for i in range(20):
                    batch=f'B{i:02d}';rows,stock,kerf,trim,pieces=fixture(batch,1+(20*wave+i)%9);allrows.extend(rows);cases[batch]=(stock,kerf,trim,pieces)
                rng.shuffle(allrows);result=run(allrows,f'oracle{wave}')
                for batch,(stock,kerf,trim,pieces) in cases.items():
                    capacity=stock-2*trim;fits={k for k,v in pieces.items() if v+kerf<=capacity};rows=[r for r in result if r['batch_id']==batch];allocated=[r for r in rows if r['status']=='allocated'];totals=[r for r in rows if r['status']=='bar_total'];too_long=[r['piece_id'] for r in rows if r['status']=='too_long']
                    self.assertEqual(sorted(r['piece_id'] for r in allocated),sorted(fits));self.assertEqual(sorted(too_long),sorted(set(pieces)-fits));self.assertEqual(len(totals),oracle([pieces[k]+kerf for k in fits],capacity))
                    for total in totals:
                        used=0
                        for r in [r for r in allocated if r['bar_number']==total['bar_number']]:
                            used+=pieces[r['piece_id']]+kerf;self.assertEqual((int(r['used_mm']),int(r['remaining_mm'])),(used,capacity-used));self.assertLessEqual(used,capacity)
                        self.assertEqual((int(total['used_mm']),int(total['remaining_mm'])),(used,capacity-used))
                rng.shuffle(allrows);self.assertEqual(run(allrows,f'reorder{wave}'),result)
            rows=[['M','stock','S',1000,3,5]]+[['M','piece',f'P{i:02d}',300,'',''] for i in range(16)]
            t=time.perf_counter();a=run(rows,'maximum');self.assertEqual(sum(r['status']=='bar_total' for r in a),6);self.assertEqual(sum(r['status']=='allocated' for r in a),16);print('Exact cut 16 pieces, local wall milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            bulk=[[f'B{i:02d}',*r[1:]] for i in range(20) for r in rows];t=time.perf_counter();a=run(bulk,'bounded-bulk');self.assertEqual(sum(r['status']=='bar_total' for r in a),120);self.assertEqual(sum(r['status']=='allocated' for r in a),320);print('Exact cut 20x16, local wall milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            run(rows+[rows[-1]],'duplicate',False);run(rows[1:],'missing-stock',False);run(rows+[['M','piece','P16',300,'','']],'oversized',False)
            bad=[r[:] for r in rows];bad[0][-1]=500;run(bad,'impossible-trim',False)
            bad=[r[:] for r in rows];bad[1][2]='=2+2';run(bad,'unsafe-identity',False)
            run(bulk+[['B20','stock','S',1000,3,5],['B20','piece','P',300,'','']],'too-many-batches',False)

class ExactLotCostTests(unittest.TestCase):
    def test_exact_lot_cost_against_independent_order_subsets(self):
        import random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['LOGISTICS-EXACT-LOT-COST-PLAN'];rng=random.Random(826)
        def oracle(demands,opening,setup,hold):
            # Enumerate arbitrary order periods, then simulate consumption and
            # top-up just enough to meet all demand before the next chosen date.
            n=len(demands);best=None
            for bits in range(1<<n):
                chosen=[i for i in range(n) if bits>>i&1];stock=opening;cost=count=0
                for i,d in enumerate(demands):
                    if i in chosen:
                        end=next((x for x in chosen if x>i),n);q=max(0,sum(demands[i:end])-stock)
                        if q:stock+=q;cost+=setup;count+=1
                    stock-=d
                    if stock<0:break
                    cost+=hold*stock
                else:
                    rank=(cost,count)
                    if best is None or rank<best:best=rank
            return best
        def fixture(sku,demands,opening,setup,hold):
            return [["config",sku,'','',opening,setup,hold]]+[["demand",sku,i+1,d,'','',''] for i,d in enumerate(demands)]
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            cases={};data=[]
            for i in range(80):
                sku=f'S{i:02d}';d=[rng.randrange(6) for _ in range(1+i%9)];opening=rng.randrange(13);setup=rng.randrange(15);hold=rng.randrange(6);cases[sku]=(d,opening,setup,hold);data.extend(fixture(sku,d,opening,setup,hold))
            rng.shuffle(data);result=run(data,'oracle')
            for sku,(demand,opening,setup,hold) in cases.items():
                rows=[r for r in result if r['sku']==sku];summary=rows[-1];self.assertEqual(summary['status'],'horizon_total');self.assertEqual(len(rows),len(demand)+1);stock=opening;cost=count=0
                for i,(r,d) in enumerate(zip(rows,demand),1):
                    q=int(r['order_units']);self.assertGreaterEqual(q,0);self.assertEqual((int(r['period']),int(r['demand_units']),int(r['opening_inventory'])),(i,d,stock));stock+=q-d;self.assertGreaterEqual(stock,0);fee=setup if q else 0;cost+=fee+stock*hold;count+=bool(q)
                    self.assertEqual((int(r['closing_inventory']),int(r['setup_cost_cents']),int(r['holding_cost_cents']),int(r['total_cost_cents'])),(stock,fee,stock*hold,fee+stock*hold))
                self.assertEqual((cost,count),oracle(demand,opening,setup,hold));self.assertEqual(int(summary['total_cost_cents']),cost);self.assertEqual(stock,max(0,opening-sum(demand)));self.assertEqual(int(summary['order_units']),max(0,sum(demand)-opening))
            rng.shuffle(data);self.assertEqual(run(data,'reordered'),result)
            bulk=[]
            for i in range(100):bulk.extend(fixture(f'M{i:03d}',[1]*120,0,3,1))
            t=time.perf_counter();res=run(bulk,'bounded-max');self.assertEqual(len(res),12100);summ=[r for r in res if r['status']=='horizon_total'];self.assertEqual(len(summ),100);self.assertTrue(all(int(r['total_cost_cents'])==240 and int(r['order_units'])==120 and int(r['closing_inventory'])==0 for r in summ));self.assertEqual(sum(r['status']=='order' for r in res),4000);print('Exact lot cost 100 x 120 periods, local wall milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            sample=fixture('B',[2,0,5],1,2,1);run(sample+[sample[-1]],'duplicate',False);run(sample[:2]+sample[3:],'missing-period',False);run(sample[1:],'missing-config',False);run(fixture('BIG',[1]*121,0,2,1),'too-many-periods',False);run(bulk+fixture('M100',[1],0,2,1),'too-many-items',False)
            bad=[r[:] for r in sample];bad[0][1]='=1+1';run(bad,'unsafe-identity',False)
            bad=fixture('HUGE',[0]*120,10**9,0,10**6);run(bad,'cost-overflow',False)

class MakeCodeEditionTests(unittest.TestCase):
    def test_curated_make_code_local_exact_workloads_no_service(self):
        import io,json,zipfile,build_make_code as code,build_utilities,pilot_qualification as pilot,factory
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for name,(profile,max_rows) in code.WORKFLOWS.items():
                with self.subTest(workflow=name):
                    definition=next(x for x in pilot.PRODUCT_PROFILES if x[1]==name);base='FLUX-PY-INNOV-'+definition[2];contract={'kind':'curated','workflow':name};digest='a'*64
                    members=code.code_edition_members(base,contract,digest);dest=root/(profile+'.zip')
                    with zipfile.ZipFile(dest,'w') as z:
                        for k,v in members.items():z.writestr(k,v)
                    with zipfile.ZipFile(dest) as z:factory.privacy_gate(z)
                    self.assertEqual(len(code.verify_code_edition(dest,base,contract,digest,stress=True)),4)
                    design=json.loads(members['scenario-design.json']);self.assertFalse(design['autoActivate']);self.assertFalse(design['scope']['make_execution_verified']);self.assertEqual(design['modules'][1]['config']['mapper']['language'],'python')
                    # No untrusted source execution: changed code rejected at the boundary.
                    design['modules'][1]['config']['mapper']['codeEditorPython']='raise RuntimeError("untrusted")'
                    with self.assertRaises(ValueError):code.simulate(design,base,contract,members['EXEMPLE-ENTREE.json'].decode())
    def test_code_edition_enqueues_only_exact_proven_base_and_remains_unpurchasable(self):
        import os,sqlite3,json,build_make,build_make_code as code,build_utilities,pilot_qualification as pilot,titan_innovation,titan_design,titan_build,titan_discovery,factory,factory_control
        from contextlib import closing
        from unittest.mock import patch
        name='LOGISTICS-EXACT-LOT-COST-PLAN';definition=next(x for x in pilot.PRODUCT_PROFILES if x[1]==name);base='FLUX-PY-INNOV-'+definition[2];contract={'kind':'curated','workflow':name};lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]==name)
        with tempfile.TemporaryDirectory() as td:
            state=Path(td).resolve();resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot),patch.object(factory_control,'resource_snapshot',return_value=resources):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1);self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1);self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1);self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertEqual(build_make.produce_rule_editions(db,state,factory.inspect,factory.privacy_gate)['new'],0)
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(pilot,'qualify_one_product'):factory.cycle(publish=False)
                pilot.qualify_one_product(state,factory_control.defaults());self.assertIsNone(code.base_proof(state,base,contract));pilot.qualify_one_product(state,factory_control.defaults())
                if os.name!='nt':
                    self.assertIsNone(code.base_proof(state,base,contract))
                    # Test-only Windows receipt simulation, not physical proof.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['lot_cost_exact']['windows']=True;factory_control.atomic_json(path,doc)
                digest=code.base_proof(state,base,contract);self.assertIsNotNone(digest)
                report=build_make.produce_rule_editions(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(report['new'],1);self.assertFalse(report['make_import_verified']);self.assertEqual(report['commercially_qualified'],0)
                dest=state/'output'/'make-editions'/(base+'-MAKE-V1.zip');self.assertTrue(dest.is_file())
                with patch.object(factory,'STATE',state):
                    quality=factory.quality(dest);self.assertEqual(quality['status'],'make_candidate_import_review_required');self.assertFalse(quality['make_import_verified']);self.assertIn('exact_scenario_design',quality['runtime_checks'])
                self.assertEqual(build_make.produce_rule_editions(db,state,factory.inspect,factory.privacy_gate)['new'],0)
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(pilot,'qualify_one_product'):factory.cycle(publish=False)
                feed=json.loads((state/'public-catalog.json').read_bytes());matches=[r for r in feed['products'] if r['sku']==base+'-MAKE-V1'];self.assertEqual(len(matches),1)
                row=matches[0];self.assertEqual((row['family'],row['status'],row['payment_enabled']),('Make','technical_candidate',False));self.assertIn('import et exécution dans Make restent à valider',row['description']);self.assertTrue(row['title'].endswith(' — Make'));self.assertNotIn('technical_evidence',row)
                old=dest.read_bytes();doc=json.loads((state/'product-stress.json').read_bytes());doc['products']['lot_cost_exact']['sha256']='f'*64;factory_control.atomic_json(state/'product-stress.json',doc)
                with patch.object(factory,'STATE',state),self.assertRaises(ValueError):factory.quality(dest)
                self.assertEqual(dest.read_bytes(),old)

class ExactWorkshopScheduleTests(unittest.TestCase):
    def test_exact_weighted_tardiness_against_all_permutations(self):
        import itertools,random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['WORKSHOP-EXACT-WEIGHTED-TARDINESS'];rng=random.Random(921)
        def cost(jobs,order):
            t=fee=0
            for j in order:
                duration,due,weight=jobs[j];t+=duration;fee+=max(0,t-due)*weight
            return fee
        def data_for(group,jobs):return [[group,j,*values] for j,values in jobs.items()]
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            for wave in range(3):
                groups={f'G{i:02d}':{f'J{j:02d}':(rng.randrange(1,10),rng.randrange(20),rng.randrange(10)) for j in range(1+i%7)} for i in range(20)}
                rows=[r for group,jobs in groups.items() for r in data_for(group,jobs)]
                rng.shuffle(rows);result=run(rows,f'wave{wave}')
                for group,jobs in groups.items():
                    outputs=[r for r in result if r['batch']==group];summary=outputs.pop()
                    best=min((cost(jobs,p),p) for p in itertools.permutations(sorted(jobs)))
                    edd=cost(jobs,sorted(jobs,key=lambda j:(jobs[j][1],j)))
                    self.assertEqual(tuple(r['job_id'] for r in outputs),best[1]);self.assertEqual(summary['status'],'batch_total')
                    elapsed=total_late=0
                    for i,r in enumerate(outputs,1):
                        dur,due,weight=jobs[r['job_id']];end=elapsed+dur;late=max(0,end-due)
                        self.assertEqual(tuple(int(r[c]) for c in ('sequence','start_minutes','end_minutes','due_minutes','late_minutes','penalty_cents')),(i,elapsed,end,due,late,late*weight))
                        self.assertEqual(r['status'],'late' if late else 'on_time');elapsed=end;total_late+=late
                    self.assertEqual(tuple(int(summary[c]) for c in ('end_minutes','late_minutes','penalty_cents','edd_penalty_cents','savings_vs_edd_cents')),(elapsed,total_late,best[0],edd,edd-best[0]))
                rng.shuffle(rows);self.assertEqual(run(rows,f'reorder{wave}'),result)
            bulk=[]
            for g in range(20):
                jobs={'J00':(5,4,1),'J01':(3,5,20),**{f'J{i:02d}':(1,7+i,20) for i in range(2,14)}}
                bulk+=data_for(f'M{g:02d}',jobs)
            t=time.perf_counter();res=run(bulk,'bounded-max');elapsed=time.perf_counter()-t
            self.assertEqual(len(res),300);self.assertTrue(all(tuple(int(r[k]) for k in ('penalty_cents','edd_penalty_cents','savings_vs_edd_cents'))==(4,61,57) for r in res if r['status']=='batch_total'))
            print('Exact workshop 20 x 14 jobs, local wall milliseconds',round(elapsed*1000),flush=True)
            run(bulk+[bulk[-1]],'duplicate',False)
            run([['A',f'J{i}',1,10,1] for i in range(15)],'too-many-jobs',False)
            run([['G'+str(i),'J',1,10,1] for i in range(21)],'too-many-batches',False)
            for i,bad in enumerate([['A','J',0,10,1],['A','J',1,-1,1],['A','J',1,10,-1],['A','=1+1',1,10,1],['A','J',100001,10,1],['A','J',1,10,1000001]]):run([bad],f'invalid{i}',False)

class ExactRentalAssignmentTests(unittest.TestCase):
    def test_exact_rental_assignment_against_independent_exhaustion(self):
        import random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['RENTAL-EXACT-ASSET-ASSIGNMENT'];rng=random.Random(826)
        def data(batch,na,nr,pairs):
            a=[f'{batch}-A{i:02}' for i in range(na)];r=[f'{batch}-R{i:02}' for i in range(nr)]
            rows=[['asset',batch,x,'',''] for x in a]+[['request',batch,'',x,''] for x in r]+[['compatible',batch,a[i],r[j],v] for (i,j),v in pairs.items()]
            return rows,a,r
        def oracle(na,nr,pairs):
            best=(0,0)
            def visit(j,used,n,cost):
                nonlocal best
                if j==nr:best=min(best,(-n,cost));return
                visit(j+1,used,n,cost)
                for i in range(na):
                    if i not in used and (i,j) in pairs:visit(j+1,used|{i},n+1,cost+pairs[i,j])
            visit(0,set(),0,0);return -best[0],best[1]
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            for wave in range(5):
                rows=[];groups={}
                for k in range(20):
                    g=f'G{k:02}';na,nr=rng.randint(1,6),rng.randint(1,6)
                    pairs={(i,j):rng.randrange(11) for i in range(na) for j in range(nr) if rng.random()<0.58}
                    local,a,r=data(g,na,nr,pairs);rows.extend(local);groups[g]=(a,r,pairs,oracle(na,nr,pairs))
                rng.shuffle(rows);result=run(rows,f'wave{wave}')
                for g,(a,r,pairs,best) in groups.items():
                    outputs=[x for x in result if x['batch']==g];total=outputs.pop()
                    self.assertEqual((int(total['filled_requests']),int(total['cost_cents'])),best)
                    self.assertEqual(int(total['unfilled_requests']),len(r)-best[0])
                    assigned=[x for x in outputs if x['status']=='assigned']
                    self.assertEqual(len({x['asset_id'] for x in assigned}),len(assigned))
                    self.assertEqual([x['request_id'] for x in outputs],r)
                    for x in assigned:self.assertEqual(int(x['cost_cents']),pairs[(a.index(x['asset_id']),r.index(x['request_id']))])
                    for x in outputs:
                        if x['status']!='assigned':self.assertEqual(x['status'],'unfilled_capacity' if any(j==r.index(x['request_id']) for _,j in pairs) else 'no_compatible_asset')
                rng.shuffle(rows);self.assertEqual(run(rows,f'reorder{wave}'),result)
            bulk=[]
            for g in range(20):bulk.extend(data(f'B{g:02}',40,40,{(i,j):0 if i==j else 100+i+j for i in range(40) for j in range(40)})[0])
            t=time.perf_counter();res=run(bulk,'dense');print('Rental assignment 33600 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(len(res),820);self.assertTrue(all(x['cost_cents']=='0' for x in res));self.assertTrue(all(x['filled_requests']=='40' for x in res if x['status']=='batch_total'))
            rows,a,r=data('X',2,2,{(0,0):0})
            for i,bad in enumerate([rows+[rows[0]],rows+[rows[-1]],rows+[['compatible','X','other',r[0],0]],rows+[['compatible','X',a[0],r[1],-1]],rows+[['asset','Y',a[0],'','']]]):run(bad,f'invalid{i}',False)

class ExactPaymentSubsetTests(unittest.TestCase):
    def test_exact_payment_subset_against_independent_exhaustion(self):
        import itertools,random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET'];rng=random.Random(9217)
        def data(group,values,target):
            return [['payment',group,group+'-P','EUR',target]]+[['invoice',group,f'{group}-I{j:02d}','EUR',x] for j,x in enumerate(values)]
        def oracle(values,target):
            matches=[]
            for n in range(1,len(values)+1):
                for indices in itertools.combinations(range(len(values)),n):
                    if sum(values[j] for j in indices)==target:matches.append(indices)
                    if len(matches)==2:return matches
            return matches
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            rows=[];groups={}
            for k in range(100):
                group=f'G{k:03}';values=[rng.randrange(1,40) for _ in range(rng.randrange(1,12))];target=rng.randrange(1,sum(values)+10);rows.extend(data(group,values,target));groups[group]=(values,oracle(values,target))
            rng.shuffle(rows);result=run(rows,'oracle')
            for g,(values,matches) in groups.items():
                outputs=[row for row in result if row['group_id']==g];summary=outputs.pop()
                self.assertEqual(int(summary['match_count_capped']),len(matches))
                self.assertEqual(summary['status'],['no_exact_match','unique_summary','ambiguous_multiple'][len(matches)])
                if len(matches)==1:
                    self.assertEqual([x['invoice_id'] for x in outputs],[f'{g}-I{j:02d}' for j in matches[0]])
                    self.assertEqual([int(x['invoice_cents']) for x in outputs],[values[j] for j in matches[0]])
                else:self.assertEqual(outputs,[])
            rng.shuffle(rows);self.assertEqual(run(rows,'reorder'),result)
            bulk=[]
            for k in range(100):bulk.extend(data(f'B{k:03}',[2**j for j in range(24)],sum(2**j for j in range(0,24,4))))
            t=time.perf_counter();res=run(bulk,'bounded');print('Payment subset 100 x 24 invoices local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(len(res),700);self.assertTrue(all(x['match_count_capped']=='1' for x in res if x['status']=='unique_summary'))
            rows=data('X',[30,70],100)
            for i,bad in enumerate([rows+[rows[0]],rows+[rows[1]],rows+[['invoice','X','other','USD',10]],rows+[['invoice','X','other','EUR',0]],data('X',[1]*25,10),[['invoice','X','I','EUR',5]]]):run(bad,f'invalid{i}',False)

class ExactProcessAlignmentTests(unittest.TestCase):
    def test_exact_alignment_against_independent_accepted_paths(self):
        import random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['QUALITY-EXACT-PROCESS-ALIGNMENT'];rng=random.Random(938)
        transitions={('S','receive'):'A',('S','direct'):'B',('A','check'):'B',('A','cancel'):'E',('B','finish'):'E'}
        words=[('receive','check','finish'),('receive','cancel'),('direct','finish')]
        model=[['start','','','S','',''],['accept','','','E','','']]+[['transition','','',u,v,a] for (u,a),v in transitions.items()]
        def distance(log,path):
            # Independent conventional insert/delete dynamic programming.
            prev=list(range(len(path)+1))
            for i,a in enumerate(log,1):
                cur=[i]
                for j,b in enumerate(path,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1] if a==b else prev[j]+2))
                prev=cur
            return prev[-1]
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            rows=[*model];cases={}
            for i in range(100):
                case=f'C{i:03d}';log=[rng.choice(('receive','direct','check','cancel','finish','unknown')) for _ in range(rng.randrange(9))]
                cases[case]=log;rows.append(['case',case,'','','','']);rows.extend([['event',case,j,'','',a] for j,a in enumerate(log,1)])
            rng.shuffle(rows);out=run(rows,'oracle')
            for case,log in cases.items():
                moves=[r for r in out if r['case_id']==case];summary=moves.pop();state='S';seen=[];cost=matched=missing=extra=0
                for move in moves:
                    a,op=move['activity'],move['operation'];self.assertEqual(move['from_state'],state)
                    if op in ('matched','missing_event'):
                        state=transitions[state,a]
                        if op=='matched':seen.append(a);matched+=1
                        else:missing+=1
                    else:self.assertEqual(op,'extra_event');seen.append(a);extra+=1
                    self.assertEqual(move['to_state'],state);cost+=int(move['edit_cost'])
                self.assertEqual(seen,log);self.assertEqual(state,'E')
                self.assertEqual(cost,min(distance(log,w) for w in words))
                self.assertEqual(tuple(int(summary[k]) for k in ('edit_cost','matched_events','missing_events','extra_events')),(cost,matched,missing,extra))
            rng.shuffle(rows);self.assertEqual(run(rows,'reorder'),out)
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('process_alignment_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('Process alignment 19924 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual([list(x.values()) for x in out],[[str(v) for v in x] for x in expected])
            bads=[model+[['case','X','','','',''],['event','X',2,'','','finish']],model+[['case','X','','','',''],['transition','','','S','B','receive']],model+[['case','X','','','',''],['event','Y',1,'','','finish']], [['start','','','S','',''],['accept','','','E','',''],['case','X','','','','']]]
            for i,bad in enumerate(bads):run(bad,f'invalid{i}',False)

class ExactPrintStripTests(unittest.TestCase):
    def test_exact_strip_layout_against_independent_enumeration(self):
        import random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['PRINT-EXACT-STRIP-IMPOSITION'];rng=random.Random(1371)
        def brute(row):
            _,sw,sh,pw,ph,ml,mr,mt,mb,gx,gy,rot,qty=row
            W,H=sw-ml-mr,sh-mt-mb;best=0
            def packs(space,piece,gutter):
                count=0;used=0
                while used+piece<=space:count+=1;used+=piece+gutter
                return count
            for cross,depth,gc,gd,c0,d0,c1,d1 in ((W,H,gx,gy,pw,ph,ph,pw),(H,W,gy,gx,ph,pw,pw,ph)):
                p0,p1=packs(cross,c0,gc),packs(cross,c1,gc) if rot=='yes' else 0
                for a in range(packs(depth,d0,gd)+1 if p0 else 1):
                    for b in range(packs(depth,d1,gd)+1 if p1 else 1):
                        if a+b and a*d0+b*d1+(a+b-1)*gd<=depth:best=max(best,a*p0+b*p1)
            return best
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            rows=[]
            for i in range(200):
                sw,sh=rng.randint(20,120),rng.randint(20,120);pw,ph=rng.randint(10,130),rng.randint(10,130);m=[rng.randrange(5) for _ in range(4)]
                rows.append([f'J{i:03}',sw,sh,pw,ph,*m,rng.randrange(6),rng.randrange(6),'yes' if i%2 else 'no',rng.randint(1,1000)])
            result=run(rows,'oracle')
            for row,actual in zip(rows,result):
                best=brute(row);self.assertEqual(int(actual['copies_per_sheet']),best)
                if not best:self.assertEqual(actual['status'],'no_fit');continue
                _,sw,sh,pw,ph,ml,mr,mt,mb,gx,gy,rot,qty=row
                a,b,p0,p1=(int(actual[k]) for k in ('normal_strips','rotated_strips','normal_pieces_per_strip','rotated_pieces_per_strip'))
                self.assertEqual(a*p0+b*p1,best)
                self.assertEqual(int(actual['sheets_needed']),(qty+best-1)//best)
                self.assertEqual(int(actual['utilization_bps']),best*pw*ph*10000//(sw*sh))
                self.assertGreaterEqual(int(actual['sheets_saved_vs_uniform']),0)
                if rot=='no':self.assertEqual(b,0)
                if actual['strip_direction']=='horizontal':cross,depth,gc,gd,c0,d0,c1,d1=sw-ml-mr,sh-mt-mb,gx,gy,pw,ph,ph,pw
                else:cross,depth,gc,gd,c0,d0,c1,d1=sh-mt-mb,sw-ml-mr,gy,gx,ph,pw,pw,ph
                self.assertLessEqual(a*d0+b*d1+(a+b-1)*gd,depth)
                if a:self.assertLessEqual(p0*c0+(p0-1)*gc,cross)
                if b:self.assertLessEqual(p1*c1+(p1-1)*gc,cross)
            rng.shuffle(rows);self.assertEqual({x['job_id']:x for x in run(rows,'reorder')},{x['job_id']:x for x in result})
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('print_strip_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('Print strip layouts 5000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual([list(x.values()) for x in out],[[str(v) for v in x] for x in expected])
            # Max-repetition case for the exact residue optimization.
            # Both axes equal: compute the independent optimum by a
            # straightforward enumeration across all normal strips.
            wide=[[f'W{i:04}',20000,20000,10,11,0,0,0,0,0,0,'yes',1000000000] for i in range(5000)]
            optimal=max(a*(20000//10)+((20000-a*11)//10)*(20000//11) for a in range(20000//11+1))
            t=time.perf_counter();out=run(wide,'wide');print('Print strip wide layout 5000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(len(out),5000);self.assertTrue(all(int(x['copies_per_sheet'])==optimal for x in out))
            bads=[rows+[rows[0]], [['X',100,100,10,10,50,50,0,0,0,0,'yes',10]], [['X',100,100,10,10,0,0,0,0,0,0,'unknown',10]], [['X',100,100,0,10,0,0,0,0,0,0,'yes',10]]]
            for i,bad in enumerate(bads):run(bad,f'invalid{i}',False)

class ExactSupportSLATests(unittest.TestCase):
    def test_exact_civil_business_minutes_against_minute_oracle(self):
        import random,time
        from datetime import datetime,timedelta
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['SUPPORT-EXACT-BUSINESS-SLA'];rng=random.Random(13714)
        windows={0:((0,1440),),1:((540,720),(780,1020)),3:((570,1025),),4:((540,1020),)}
        closures={'2026-12-25','2027-01-01'}
        def hr(v):return f'{v//60:02}:{v%60:02}'
        def stamp(t):return t.isoformat(timespec='minutes')
        model=[['window','',wd,hr(a),hr(b),'','','','',''] for wd,pairs in windows.items() for a,b in pairs]+[['closure','','','','',d,'','','',''] for d in sorted(closures)]
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            rows=[*model];expected={}
            for i in range(100):
                key=f'T{i:03d}';a=datetime(2026,12,22)+timedelta(minutes=rng.randrange(12*1440));span=rng.randrange(5*1440);b=a+timedelta(minutes=span);target=rng.randint(1,1000);status='open' if i%2 else 'closed'
                rows.append(['ticket',key,'','','','',stamp(a),stamp(b),target,status]);pauses=[]
                for _ in range(rng.randrange(5)):
                    if not span:break
                    x=rng.randrange(span);y=rng.randrange(x+1,span+1);pauses.append((x,y));rows.append(['pause',key,'','','','',stamp(a+timedelta(minutes=x)),stamp(a+timedelta(minutes=y)),'',''])
                gross=paused=0
                for m in range(span):
                    t=a+timedelta(minutes=m);minute=t.hour*60+t.minute
                    active=t.date().isoformat() not in closures and any(x<=minute<y for x,y in windows.get(t.weekday(),()))
                    gross+=int(active);paused+=int(active and any(x<=m<y for x,y in pauses))
                net=gross-paused;label=('closed_breached' if net>target else 'closed_within') if status=='closed' else ('open_breached' if net>target else 'open_at_limit' if net==target else 'open_remaining')
                expected[key]=[key,span,gross,paused,net,target,max(0,target-net),max(0,net-target),label]
            rng.shuffle(rows);out=run(rows,'oracle')
            self.assertEqual([list(x.values()) for x in out],[[str(v) for v in expected[k]] for k in sorted(expected)])
            rng.shuffle(rows);self.assertEqual(run(rows,'reorder'),out)
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('support_sla_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('Support SLA 3024 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual([list(x.values()) for x in out],[[str(v) for v in x] for x in expected])
            bads=[model+[['window','',1,'10:00','11:00','','','','','']],
                  model+[['pause','UNKNOWN','','','','','2026-12-24T10:00','2026-12-24T11:00','','']],
                  model+[['ticket','X','','','','','2026-12-24T10:00+01:00','2026-12-24T11:00+01:00',60,'closed']],
                  model+[['ticket','X','','','','','2026-12-24T10:00','2026-12-24T11:00',60,'closed'],['pause','X','','','','','2026-12-24T09:00','2026-12-24T10:30','','']]]
            for i,bad in enumerate(bads):run(bad,f'invalid{i}',False)

class ExactShiftOEETests(unittest.TestCase):
    def test_exact_oee_against_second_oracle(self):
        import random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['MANUFACTURING-EXACT-SHIFT-OEE'];rng=random.Random(13725)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    w=csv.writer(stream);w.writerow(h.split(','));w.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.reader(stream))[1:]
            rows=[];expected=[]
            def ratio(a,b):return str(a*10000//b) if b else ''
            for i in range(150):
                key=f'S{i:03d}';start=rng.randrange(200);span=rng.randrange(1,180);end=start+span;ideal=rng.randrange(1,4001)
                masks={'excluded':set(),'stop':set()}
                for kind in masks:
                    for _ in range(rng.randrange(7)):
                        x=rng.randrange(start,end);y=rng.randrange(x+1,end+1)
                        rows.append([kind,key,x,y,'','','']);masks[kind].update(range(x,y))
                ex=len(masks['excluded']);st=len(masks['stop']-masks['excluded']);planned=(span-ex)*1000;runtime=planned-st*1000
                total=rng.randrange(runtime//ideal+1);good=rng.randrange(total+1)
                if i%7==0:total=runtime//ideal+1;good=total
                rows.append(['shift',key,start,end,ideal,total,good])
                label=('review_no_planned_time' if total else 'no_planned_time') if not planned else ('review_no_run_time' if total else 'no_run_time') if not runtime else 'review_ideal_cycle' if total*ideal>runtime else 'no_parts' if not total else 'ok'
                base=[key,span,ex,planned,st*1000,runtime,total,good,ratio(runtime,planned)]
                more=['']*6 if label.startswith('review') else [ratio(total*ideal,runtime),ratio(good,total),ratio(good*ideal,planned),runtime-total*ideal,(total-good)*ideal,good*ideal]
                expected.append([str(x) for x in base+more+[label]])
            rng.shuffle(rows);out=run(rows,'oracle');self.assertEqual(out,expected)
            rng.shuffle(rows);self.assertEqual(run(rows,'reorder'),out)
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('shift_oee_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('OEE 20000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(out,[[str(v) for v in x] for x in expected])
            bads=[[['stop','N',0,1,'','','']], [['shift','S',0,10,1000,1,2]], [['shift','S',0,10,1000,1,1],['stop','S',0,11,'','','']], [['shift','S',0,10,0,1,1]], [['shift','S',0,10,1000,1,1],['shift','S',0,10,1000,1,1]]]
            for i,bad in enumerate(bads):run(bad,f'invalid{i}',False)

class ExactEventRoomTests(unittest.TestCase):
    def test_exact_room_minimum_against_minute_oracle(self):
        import random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['EVENT-EXACT-ROOM-POOL'];rng=random.Random(144)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(h.split(','));writer.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            rows=[];oracles={}
            for i in range(150):
                pool=f'P{i:03d}';cap=rng.randrange(8);rows.append(['pool',pool,'','','','','',cap]);times={}
                for j in range(rng.randrange(20)):
                    key=f'B{j:02d}';a=rng.randrange(10,150);b=a+rng.randrange(1,30);setup=rng.randrange(10);reset=rng.randrange(10)
                    rows.append(['booking',pool,key,a,b,setup,reset,'']);times[key]=(a-setup,b+reset)
                occupancy=[sum(a<=t<b for a,b in times.values()) for t in range(200)]
                peak=max(occupancy);oracles[pool]=(cap,times,peak,str(occupancy.index(peak)) if peak else '')
            rng.shuffle(rows);out=run(rows,'oracle');rng.shuffle(rows);self.assertEqual(out,run(rows,'reorder'))
            for pool,(cap,times,peak,at) in oracles.items():
                group=[r for r in out if r['pool_id']==pool];total=group.pop()
                self.assertEqual((total['minimum_rooms'],total['additional_rooms'],total['first_peak_min']),(str(peak),str(max(0,peak-cap)),at))
                self.assertCountEqual([r['booking_id'] for r in group],times)
                self.assertEqual(max([int(r['virtual_room']) for r in group]+[0]),peak)
                occupied={}
                for r in group:
                    key=r['booking_id'];a,b=times[key];room=int(r['virtual_room'])
                    self.assertEqual((int(r['occupied_start_min']),int(r['occupied_end_min'])),(a,b))
                    self.assertEqual(r['status'],'assigned' if room<=cap else 'additional_room_required')
                    minutes=set(range(a,b));prev=occupied.setdefault(room,set());self.assertFalse(minutes&prev);prev.update(minutes)
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('event_room_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('Event rooms 20000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual([list(r.values()) for r in out],[[str(x) for x in r] for r in expected])
            pool=['pool','P','','','','','',2]
            booking=['booking','P','B',5,10,0,0,'']
            for i,bad in enumerate([[booking],[pool,pool],[pool,booking,booking],[pool,['booking','P','B',5,10,6,0,'']],[pool,['booking','P','B',5,5,0,0,'']],[pool,['booking','P','B',5,10,0,0,2]]]):
                run(bad,f'invalid{i}',False)

class ExactSupplierTiersTests(unittest.TestCase):
    def test_supplier_tiers_against_exhaustive_oracle(self):
        import itertools,random,time
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['PROCUREMENT-EXACT-SUPPLIER-TIERS'];rng=random.Random(145)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(h.split(','));writer.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.DictReader(stream))
            rows=[];expected=[]
            for i in range(180):
                key=f'R{i:03d}';demand=rng.randrange(1,24);excess=rng.randrange(4);cap=demand+excess
                rows.append(['request',key,'',demand,excess,'EUR','','','','','',''])
                vendors=[]
                for j in range(rng.randrange(1,5)):
                    sid=f'S{j}';pack=rng.randrange(1,5);minimum=rng.randrange(1,7);maximum=rng.randrange(minimum,13);fee=rng.randrange(30)
                    rows.append(['supplier',key,sid,'','','',pack,minimum,maximum,fee,'',''])
                    table={1:rng.randrange(1,101),maximum:rng.randrange(1,101)}
                    for a,b in table.items():rows.append(['tier',key,sid,'','','','','','','',a,b])
                    vendors.append((sid,pack,minimum,maximum,fee,table))
                choices=[[0]+[q for q in range(mn,mx+1) if q%pack==0] for _,pack,mn,mx,_,_ in vendors]
                def invoice(v,q):
                    _,_,_,_,fee,table=v;return 0 if not q else q*table[max(k for k in table if k<=q)]+fee
                plans=[(sum(invoice(v,q) for v,q in zip(vendors,plan)),sum(plan)-demand,sum(q>0 for q in plan),plan) for plan in itertools.product(*choices) if demand<=sum(plan)<=cap]
                if not plans:expected.append([key,'',demand,'','','','','','','','EUR','no_feasible_plan']);continue
                cost,over,active,plan=min(plans)
                for v,q in zip(vendors,plan):
                    sid,_,_,_,fee,table=v
                    expected.append([key,sid,demand,q,table[max(k for k in table if k<=q)] if q else 0,fee if q else 0,invoice(v,q),'','','','EUR','selected' if q else 'not_selected'])
                expected.append([key,'',demand,'','','','',sum(plan),over,cost,'EUR','optimal_total'])
            rng.shuffle(rows);out=run(rows,'oracle');self.assertEqual([list(r.values()) for r in out],[[str(x) for x in r] for r in expected])
            rng.shuffle(rows);self.assertEqual(out,run(rows,'reorder'))
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('supplier_tiers_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('Supplier tiers 6144 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual([list(r.values()) for r in out],[[str(x) for x in r] for r in expected])
            request=['request','R','',8,2,'EUR','','','','','','']
            supplier=['supplier','R','A','','','',2,2,10,10,'','']
            tier=['tier','R','A','','','','','','','',1,100]
            for i,bad in enumerate([[supplier,tier],[request,supplier],[request,supplier,tier,tier],[request,supplier,['tier','R','A','','','','','','','',11,100]],[request,supplier,['tier','R','B','','','','','','','',1,100]],[request,request]]):
                run(bad,f'invalid{i}',False)

class ExactEnergyPeakTests(unittest.TestCase):
    def test_energy_peak_against_minute_oracle(self):
        import random,time
        from fractions import Fraction
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['ENERGY-EXACT-ROLLING-PEAK'];rng=random.Random(146)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(h.split(','));writer.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.reader(stream))[1:]
            rows=[];expected=[]
            for i in range(180):
                key=f'M{i:03d}';width=rng.randrange(1,70);threshold=rng.randrange(2500);start=rng.randrange(100);a=start
                rows.append(['config',key,'','','',width,threshold]);minute=[];total=0
                for j in range(rng.randrange(12)):
                    duration=rng.randrange(1,19);wh=rng.randrange(500);rows.append(['reading',key,a,a+duration,wh,'','']);minute.extend([Fraction(wh,duration)]*duration);total+=wh;a+=duration
                base=[key,width,threshold,total,len(minute)]
                if not minute:more=['','','','','','missing_data']
                elif len(minute)<width:more=['','','','','','insufficient_coverage']
                else:
                    values=[sum(minute[t:t+width])*60/width for t in range(len(minute)-width+1)]
                    peak=max(values);at=start+values.index(peak);label='above_threshold' if peak>threshold else 'at_threshold' if peak==threshold else 'below_threshold'
                    more=[at,at+width,peak.numerator,peak.denominator,peak.numerator//peak.denominator,label]
                expected.append(base+more)
            rng.shuffle(rows);out=run(rows,'oracle');self.assertEqual(out,[[str(v) for v in x] for x in expected])
            rng.shuffle(rows);self.assertEqual(out,run(rows,'reorder'))
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('energy_peak_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('Rolling energy peak 20000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(out,[[str(v) for v in x] for x in expected])
            config=['config','M','','','',15,2000];reading=['reading','M',0,10,100,'','']
            for i,bad in enumerate([[reading],[config,config],[config,reading,reading],[config,reading,['reading','M',9,15,100,'','']],[config,['reading','M',5,4,0,'','']],[config,['reading','M',0,10,-1,'','']]]):run(bad,f'invalid{i}',False)

class ExactPChartTests(unittest.TestCase):
    def test_pchart_count_boundaries_against_exhaustive_oracle(self):
        import random,time
        from fractions import Fraction
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['QUALITY-EXACT-PCHART-REVIEW'];rng=random.Random(147)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(h.split(','));writer.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.reader(stream))[1:]
            rows=[];expected=[]
            for i in range(150):
                key=f'P{i:03d}';p=Fraction(rng.randrange(1,10),10);base=[]
                for j in range(20 if i%7 else 19):
                    n=100+10*rng.randrange(10);d=int(n*p)
                    if i%9==0:d=0
                    elif i%11==0 and j==0:d=n
                    base.append((n,d));rows.append(['baseline',key,f'B{j:02d}',n,d])
                N=sum(n for n,d in base);D=sum(d for n,d in base);rate=Fraction(D,N)
                def square(n,d):
                    return (Fraction(d,n)-rate)**2*n/(rate*(1-rate))
                if len(base)<20:state='baseline_insufficient'
                elif rate in (0,1):state='baseline_degenerate'
                elif any(n*rate<5 or n*(1-rate)<5 for n,d in base):state='baseline_small_expected'
                elif any(square(n,d)>9 for n,d in base):state='baseline_review'
                else:state=None
                for j in range(5):
                    n=rng.randrange(1,201);d=rng.randrange(n+1);sample=f'M{j}';rows.append(['monitor',key,sample,n,d])
                    if state:more=['','','','',state]
                    elif n*rate<5 or n*(1-rate)<5:more=['','','','','monitor_small_expected']
                    else:
                        low=[v for v in range(n+1) if Fraction(v,n)<rate and square(n,v)>9]
                        high=[v for v in range(n+1) if Fraction(v,n)>rate and square(n,v)>9]
                        z=square(n,d);status='below_lower' if d in low else 'above_upper' if d in high else 'no_single_point_signal'
                        more=[max(low) if low else '',min(high) if high else '',z.numerator,z.denominator,status]
                    expected.append([key,sample,n,d,len(base),N,D,*more])
            rng.shuffle(rows);out=run(rows,'oracle');self.assertEqual(out,[[str(v) for v in x] for x in expected])
            rng.shuffle(rows);self.assertEqual(out,run(rows,'reorder'))
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('pchart_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('P chart 20000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(out,[[str(v) for v in x] for x in expected])
            baseline=['baseline','P','B',100,10]
            for i,bad in enumerate([[baseline,baseline],[baseline,['monitor','P','B',100,5]],[['monitor','P','A',0,0]],[['baseline','P','A',10,11]],[['sample','P','A',10,1]]]):run(bad,f'invalid{i}',False)

class ExactMenuPurchaseTests(unittest.TestCase):
    def test_menu_purchase_against_fraction_oracle(self):
        import random,time
        from fractions import Fraction
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['CATERING-EXACT-MENU-PURCHASE'];rng=random.Random(148)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(h.split(','));writer.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.reader(stream))[1:]
            rows=[];expected=[]
            for i in range(150):
                key=f'P{i:03d}';items=[]
                for j in range(1+i%6):
                    base,target,qty,yield_bp=rng.randrange(1,20),rng.randrange(20),rng.randrange(1,20),rng.randrange(1000,10001)
                    recipe=f'R{j}';rows.append(['recipe',key,recipe,'','',base,target,'','','','',''])
                    rows.append(['ingredient',key,recipe,'I','g','','',qty,yield_bp,'','',''])
                    items.append((base,target,qty,yield_bp))
                net=sum(Fraction(q*t,b) for b,t,q,y in items);gross=sum(Fraction(q*t*10000,b*y) for b,t,q,y in items)
                if i%7==0:extra=['','','','','','','missing_supply']
                else:
                    have,pack,cents=rng.randrange(25),rng.randrange(1,25),rng.randrange(100)
                    rows.append(['supply',key,'','I','g','','','','',have,pack,cents])
                    packs=next(k for k in range(10000) if have+k*pack>=gross);surplus=have+packs*pack-gross
                    extra=[have,packs,packs*pack,packs*cents,surplus.numerator,surplus.denominator,'purchase_required' if packs else 'stock_sufficient']
                expected.append([key,'I','g',len(items),net.numerator,net.denominator,gross.numerator,gross.denominator,*extra])
            rng.shuffle(rows);out=run(rows,'oracle');self.assertEqual(out,[[str(v) for v in x] for x in expected])
            rng.shuffle(rows);self.assertEqual(out,run(rows,'reorder'))
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('menu_purchase_exact',4)
            t=time.perf_counter();out=run(dense,'dense');print('Menu purchase 20000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(out,[[str(v) for v in x] for x in expected])
            recipe=['recipe','P','R','','',2,1,'','','','',''];item=['ingredient','P','R','I','g','','',2,9000,'','',''];supply=['supply','P','','I','g','','','','',0,1,1]
            bad_unit=supply.copy();bad_unit[4]='ml'
            zero_yield=item.copy();zero_yield[8]=0
            for i,bad in enumerate([[recipe],[item],[recipe,recipe,item],[recipe,item,item],[recipe,item,bad_unit],[recipe,zero_yield],[recipe,item,supply,supply]]):run(bad,f'invalid{i}',False)

class ContactQueueStaffingTests(unittest.TestCase):
    def test_staffing_minimum_against_independent_stationary_distribution(self):
        import random,time
        from decimal import Decimal,localcontext
        from math import factorial
        from build_utilities import CURATED_WORKFLOWS
        h,o,f,e,body=CURATED_WORKFLOWS['CONTACT-CENTER-QUEUE-STAFFING']
        rng=random.Random(151)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',encoding='utf8',newline='') as stream:
                    writer=csv.writer(stream);writer.writerow(h.split(','));writer.writerows(rows)
                q=subprocess.run([sys.executable,str(app),str(src),str(dst)],capture_output=True,timeout=40)
                if not ok:self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(q.returncode,0,q.stderr.decode(errors='replace'))
                with dst.open(encoding='utf8',newline='') as stream:return list(csv.reader(stream))[1:]
            rows=[];expected=[]
            with localcontext() as ctx:
                ctx.prec=50
                for i in range(150):
                    key=f'I{i:03d}';calls=rng.randint(1,100);duration=rng.randint(300,3600);handle=rng.randint(1,300);s=rng.randint(0,120)
                    target=rng.randint(5000,9900);occ=rng.randint(5000,9900);shrink=rng.randint(0,5000);cap=rng.randint(1,100)
                    rows.append([key,calls,duration,handle,s,target,occ,shrink,cap])
                    a=Decimal(calls*handle)/duration;load=(calls*handle*1000+duration//2)//duration
                    result=[key,load,'','','','','','','cap_insufficient']
                    for n in range(1,cap+1):
                        if calls*handle*10000>duration*n*occ:continue
                        rho=a/n;tail=a**n/Decimal(factorial(n))/(1-rho);pwait=tail/(sum(a**k/Decimal(factorial(k)) for k in range(n))+tail)
                        pservice=1-pwait*(-(n-a)*s/handle).exp();gap=pservice-Decimal(target)/10000
                        if abs(gap)<=Decimal('1e-10'):result[-1]='boundary_review';break
                        if gap>0:
                            scheduled=next(k for k in range(n,2001) if k*(10000-shrink)>=n*10000)
                            result=[key,load,n,scheduled,round(pwait*10000),round(pservice*10000),round(rho*10000),round(pwait*handle/(n-a)*1000),'modeled_target_met'];break
                    expected.append(result)
            rng.shuffle(rows);out=run(rows,'oracle');self.assertEqual(out,[[str(v) for v in x] for x in expected])
            rng.shuffle(rows);self.assertEqual(out,run(rows,'reorder'))
            from pilot_qualification import independent_workload
            dense,expected=independent_workload('contact_queue_staff',4)
            t=time.perf_counter();out=run(dense,'dense');print('Contact queue 20000 rows local milliseconds',round((time.perf_counter()-t)*1000),flush=True)
            self.assertEqual(out,[[str(v) for v in x] for x in expected])
            row=['I',10,600,60,10,8000,9000,2000,50]
            for i,bad in enumerate([[row,row],[['I',10,0,*row[3:]]],[['I',10,600,60,10,10000,9000,2000,50]],[['I',10,600,60,10,8000,10000,2000,50]],[['I',10,600,60,10,8000,9000,10000,50]],[['I',10,600,60,10,8000,9000,2000,501]]]):run(bad,f'invalid{i}',False)

class FleetEnergyExactTests(unittest.TestCase):
    def test_exact_fleet_energy_allocation_against_exhaustive_oracle(self):
        import csv,itertools,random,subprocess,sys,time
        from build_utilities import CURATED_WORKFLOWS,source
        from pilot_qualification import independent_workload
        h,o,_,_,body=CURATED_WORKFLOWS['FLEET-EXACT-ENERGY-ALLOCATION']
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',newline='',encoding='utf8') as stream:csv.writer(stream).writerows([h.split(',')]+rows)
                r=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=60)
                if not ok:self.assertNotEqual(r.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(r.returncode,0,r.stderr.decode(errors='replace'))
                with dst.open(newline='',encoding='utf8') as stream:return list(csv.reader(stream))[1:]
            rng=random.Random(9953);rows=[];cases={}
            for k in range(250):
                plan=f'P{k:04d}';ns=rng.randint(1,3);nv=rng.randint(1,3)
                slots=[(rng.randint(0,3),rng.randint(-5,5)) for _ in range(ns)];vehicles=[]
                for _ in range(nv):
                    start=rng.randrange(ns);vehicles.append((start,rng.randint(start+1,ns),rng.randint(0,4),rng.randint(1,3)))
                for i,(cap,price) in enumerate(slots):rows.append(['slot',plan,'S'+str(i),i,cap,'credit' if price<0 else 'charge',abs(price),'','','',''])
                for i,v in enumerate(vehicles):rows.append(['vehicle',plan,'V'+str(i),'','','','',*v])
                choices=[]
                for start,end,need,limit in vehicles:
                    choices.append([a for a in itertools.product(*(range(min(limit,need,cap)+1) if start<=j<end else range(1) for j,(cap,price) in enumerate(slots))) if sum(a)<=need])
                best=(0,0)
                for per in itertools.product(*choices):
                    total=list(map(sum,zip(*per)))
                    if any(n>s[0] for n,s in zip(total,slots)):continue
                    best=min(best,(-sum(total),sum(n*s[1] for n,s in zip(total,slots))))
                cases[plan]=(slots,vehicles,best)
            rng.shuffle(rows);out=run(rows,'random');seen=set();alloc={p:[] for p in cases}
            for row in out:
                plan,kind,v,s,amount,required,left,cost,status=row;slots,vehicles,best=cases[plan]
                if kind=='allocation':
                    i,j=int(v[1:]),int(s[1:]);self.assertTrue(vehicles[i][0]<=j<vehicles[i][1]);self.assertTrue(0<int(amount)<=vehicles[i][3]);self.assertEqual(int(cost),int(amount)*slots[j][1]);alloc[plan].append((i,j,int(amount),int(cost)))
                elif kind=='plan':
                    self.assertNotIn(plan,seen);seen.add(plan);self.assertEqual((-int(amount),int(cost)),best)
                    self.assertEqual(sum(a[2] for a in alloc[plan]),int(amount));self.assertEqual(sum(a[3] for a in alloc[plan]),int(cost))
                    demand=sum(v[2] for v in vehicles);self.assertEqual((int(required),int(left)),(demand,demand-int(amount)))
                    for i,v in enumerate(vehicles):self.assertLessEqual(sum(a[2] for a in alloc[plan] if a[0]==i),v[2])
                    for j,s in enumerate(slots):self.assertLessEqual(sum(a[2] for a in alloc[plan] if a[1]==j),s[0])
            self.assertEqual(seen,set(cases));rng.shuffle(rows);self.assertEqual(run(rows,'reordered'),out)
            dense,expected=independent_workload('fleet_energy_exact',4);start=time.perf_counter();self.assertEqual(run(dense,'dense'),[[str(v) for v in r] for r in expected]);print('Fleet planning 5000 rows local wall milliseconds',round((time.perf_counter()-start)*1000),flush=True)
            sample=[['slot','P','S0',0,2,'credit',100,'','','',''],['vehicle','P','V0','','','','',0,1,1,1]]
            for i,bad in enumerate([[sample[0],*sample],[sample[0],['vehicle','P','V0','','','','',0,2,1,1]],[['slot','P','S0',1,2,'credit',100,'','','',''],sample[1]],[['slot','P','S0',0,2,'credit','-0.1','','','',''],sample[1]]]):run(bad,f'invalid{i}',False)


class IntermittentDemandTests(unittest.TestCase):
    def test_exact_forecast_and_chronological_backtest(self):
        import csv,random,subprocess,sys,time
        from fractions import Fraction
        from build_utilities import CURATED_WORKFLOWS,source
        from pilot_qualification import independent_workload

        def oracle_forecast(history):
            n=len(history)
            if n==0:return [0,0,0]
            events=[(i,x) for i,x in enumerate(history,1) if x]
            def rnd(v):
                q,r=divmod(v.numerator,v.denominator);return q+int(2*r>=v.denominator)
            avg=rnd(Fraction(1000*sum(history),n))
            if not events:return [avg,0,0]
            d=Fraction(4,5);a=Fraction(1,5);m=len(events);first=events[0][0]
            size=events[0][1]*d**(m-1)+sum(a*value*d**(m-1-j) for j,(_,value) in enumerate(events[1:],1))
            interval=first*d**(m-1)+sum(a*(events[j][0]-events[j-1][0])*d**(m-1-j) for j in range(1,m))
            prob=Fraction(1,first)*d**(n-first)+sum(a*d**(n-t) for t,_ in events[1:])
            return [avg,rnd(900*size/interval),rnd(1000*size*prob)]

        def oracle_item(key,history):
            n=len(history);idx=[t for t,x in enumerate(history,1) if x];run=n-(idx[-1] if idx else 0);k=max(8,(n+3)//4);train=n-k;end=oracle_forecast(history);prefix=[key,n,len(idx),run]
            if n<24 or sum(t<=train for t in idx)<2:return prefix+['','','']+end+['']*8+['insufficient_training_history']
            bias=[0]*3;errors=[0]*3
            for end_t in range(train,n):
                guesses=oracle_forecast(history[:end_t]);actual=1000*history[end_t]
                for j,g in enumerate(guesses):errors[j]+=abs(g-actual);bias[j]+=g-actual
            actual=sum(history[train:]);stats=prefix+[train,k,actual]+end+errors+bias
            if actual==0:return stats+['','','zero_only_holdout']
            order=sorted(range(3),key=lambda j:(errors[j],abs(bias[j]),j));selected=order[0];tie=(errors[order[0]],abs(bias[order[0]]))==(errors[order[1]],abs(bias[order[1]]))
            return stats+[('expanding_mean','croston_sba','tsb')[selected],end[selected],'backtest_tie' if tie else 'backtest_compared']
        h,o,_,_,body=CURATED_WORKFLOWS['SUPPLY-INTERMITTENT-DEMAND-BACKTEST']
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',newline='',encoding='utf8') as stream:csv.writer(stream).writerows([h.split(',')]+rows)
                r=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=60)
                if not ok:self.assertNotEqual(r.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(r.returncode,0,r.stderr.decode(errors='replace'))
                with dst.open(newline='',encoding='utf8') as stream:return list(csv.reader(stream))[1:]
            rng=random.Random(155);cases={'A':[5 if t%4==0 else 0 for t in range(1,25)],'B':[0]*24,'C':[3,0,3]+[0]*25,'D':[2,2,2],'E':[4]*24}
            for i in range(150):cases[f'R{i:03d}']=[rng.randint(1,100) if rng.random()<0.3 else 0 for _ in range(rng.randint(12,65))]
            rows=[[k,t,x] for k,hist in cases.items() for t,x in enumerate(hist,1)];rng.shuffle(rows)
            expected=[[str(v) for v in oracle_item(k,hist)] for k,hist in sorted(cases.items())]
            actual=run(rows,'random');self.assertEqual(actual,expected);rng.shuffle(rows);self.assertEqual(run(rows,'reordered'),actual)
            dense,expected=independent_workload('sparse_demand',4);start=time.perf_counter();self.assertEqual(run(dense,'dense'),[[str(v) for v in r] for r in expected]);print('Intermittent demand 20000 rows local milliseconds',round((time.perf_counter()-start)*1000),flush=True)
            # With hundreds of zero observations TSB tends to zero, unlike SBA.
            long=[1000000000,0,1000000000]+[0]*727;result=run([['L',t,x] for t,x in enumerate(long,1)],'long')[0];self.assertEqual(result[9],'0');self.assertEqual(result[-1],'zero_only_holdout');self.assertGreater(int(result[8]),0)
            invalids=[[['I',1,5],['I',3,2]],[['I',1,5],['I',1,5]],[['I',1,-1]],[['I',731,1]],[['I',1,1000000001]]]
            for i,bad in enumerate(invalids):run(bad,f'invalid{i}',False)


class RightCensoredReliabilityTests(unittest.TestCase):
    def test_exact_risk_sets_greenwood_quantiles_and_restricted_mean(self):
        import csv,random,subprocess,sys,time
        from build_utilities import CURATED_WORKFLOWS,source
        from pilot_qualification import independent_workload
        from fractions import Fraction
        from decimal import Decimal,localcontext,ROUND_HALF_UP
        from math import prod

        def km_oracle(cohort,obs,horizon):
            n=len(obs);times=sorted({t for t,_ in obs});curve=[]
            def rnd(f,scale):
                q,r=divmod(f.numerator*scale,f.denominator);return q+int(2*r>=f.denominator)
            def direct(t):
                factors=[];terms=[];fail_count=0
                for x in times:
                    if x>t:break
                    d=sum(1 for tt,ev in obs if tt==x and ev=='failure');risk=sum(tt>=x for tt,_ in obs)
                    if d:
                        factors.append(Fraction(risk-d,risk));fail_count+=d
                        if d<risk:terms.append(Fraction(d,risk*(risk-d)))
                s=prod(factors,start=Fraction(1));se=''
                if fail_count and 0<s<1:
                    v=s*s*sum(terms)
                    with localcontext() as ctx:
                        ctx.prec=80;se=int((Decimal(v.numerator)/Decimal(v.denominator)).sqrt().__mul__(Decimal(1000000)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
                return s,se
            for t in times:
                d=sum(tt==t and ev=='failure' for tt,ev in obs);c=sum(tt==t and ev=='right_censored' for tt,ev in obs);risk=sum(tt>=t for tt,_ in obs);survival,se=direct(t)
                curve.append([cohort,'curve',t,n,risk,d,c,rnd(survival,1000000),se,'','','','','failure_observed' if d else 'right_censor_only'])
            q=[next((t for t in times if direct(t)[0]<=threshold),'') for threshold in (Fraction(3,4),Fraction(1,2),Fraction(1,4))];f=sum(e=='failure' for _,e in obs);c=n-f
            if horizon>times[-1]:hvalues=['','',''];code='horizon_beyond_followup'
            else:
                boundaries=sorted({0,horizon,*[t for t in times if 0<t<horizon]});integral=sum((b-a)*direct(a)[0] for a,b in zip(boundaries,boundaries[1:]));s,se=direct(horizon);hvalues=[rnd(s,1000000),se,rnd(integral,1000)]
                code='no_observed_failures' if not f else 'median_not_reached' if q[1]=='' else 'observational_estimate'
            return curve+[[cohort,'summary',horizon,n,'',f,c,*hvalues,*q,code]]
        h,o,_,_,body=CURATED_WORKFLOWS['QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY']
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                src=root/(name+'-in.csv');dst=root/(name+'-out.csv')
                with src.open('w',newline='',encoding='utf8') as stream:csv.writer(stream).writerows([h.split(',')]+rows)
                r=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=60)
                if not ok:self.assertNotEqual(r.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(r.returncode,0,r.stderr.decode(errors='replace'))
                with dst.open(newline='',encoding='utf8') as stream:return list(csv.reader(stream))[1:]
            rng=random.Random(157);cases={'A':[(2,'failure'),(2,'right_censored'),(4,'failure'),(5,'right_censored')],'B':[(5,'right_censored')]*4,'C':[(0,'failure')]*3,'D':[(10,'failure'),(10,'failure')]}
            for i in range(150):cases[f'R{i:03d}']=[(rng.randrange(0,20),rng.choice(['failure','right_censored'])) for _ in range(rng.randrange(1,30))]
            rows=[[k,f'U{i}',t,e,7] for k,obs in cases.items() for i,(t,e) in enumerate(obs)];rng.shuffle(rows)
            expected=[[str(v) for v in x] for k,obs in sorted(cases.items()) for x in km_oracle(k,obs,7)]
            actual=run(rows,'random');self.assertEqual(actual,expected);rng.shuffle(rows);self.assertEqual(run(rows,'reordered'),actual)
            dense,expected=independent_workload('km_reliability',4);start=time.perf_counter();self.assertEqual(run(dense,'dense'),[[str(v) for v in r] for r in expected]);print('Right censored reliability 20000 rows local milliseconds',round((time.perf_counter()-start)*1000),flush=True)
            # Fully observed cohort: ordinary mean restricted at final follow-up.
            result=run([['M','U1',0,'failure',4],['M','U2',2,'failure',4],['M','U3',4,'failure',4]],'complete')[-1];self.assertEqual(result[9],'2000');self.assertEqual(result[11],'2');self.assertEqual(result[7],'0')
            sample=['A','U1',2,'failure',4]
            for i,bad in enumerate([[sample,sample],[sample,['B','U2',4,'failure',5]],[['A','U1',2,'interval_censored',4]],[['A','U1',-1,'failure',4]],[['A','U1',1,'right_censored',0]]]):run(bad,f'invalid{i}',False)
            big=[['L',f'U{i}',i,'failure' if i%2 else 'right_censored',2500] for i in range(1,5001)];t=time.perf_counter();curve=run(big,'maximum');self.assertEqual(len(curve),5001);self.assertTrue(all(len(v)<200 for row in curve for v in row));print('5000 observation cohort local milliseconds',round((time.perf_counter()-t)*1000),flush=True)

class ExactLabelReviewTests(unittest.TestCase):
    def test_exact_candidates_against_exhaustive_reference(self):
        import random,time,csv,subprocess,tempfile,sys
        from fractions import Fraction
        from pathlib import Path
        from build_utilities import CURATED_WORKFLOWS,source
        from pilot_qualification import independent_workload
        h,o,_,_,body=CURATED_WORKFLOWS['PROCUREMENT-EXACT-LABEL-REVIEW']
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                inp=root/(name+'-in.csv');outp=root/(name+'-out.csv')
                with inp.open('w',newline='',encoding='utf8') as stream:csv.writer(stream).writerows([h.split(',')]+rows)
                p=subprocess.run([sys.executable,'-I',str(app),str(inp),str(outp)],capture_output=True,timeout=60)
                if not ok:self.assertNotEqual(p.returncode,0);self.assertFalse(outp.exists());return
                self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'))
                with outp.open(newline='',encoding='utf8') as stream:return list(csv.reader(stream))[1:]
            rng=random.Random(158);vocab=['acier','vis','alu','joint','cuivre','noir','long','m10','m12','boulon'];rows=[];expected=[]
            def roundbp(score):
                q,r=divmod(score.numerator*10000,score.denominator);return q+int(r*2>=score.denominator)
            for i in range(150):
                fam=f'F{i:03d}';references={f'R{j:02d}':set(rng.sample(vocab,rng.randrange(1,8))) for j in range(rng.randrange(1,20))}
                rows.extend(['reference',fam,k,' '.join(sorted(v)),''] for k,v in references.items())
                for j in range(6):
                    q=f'Q{j:02d}';tokens=set(rng.sample(vocab,rng.randrange(1,8)));threshold=rng.randrange(1,10001);rows.append(['query',fam,q,' '.join(sorted(tokens)),threshold]);scores=[(Fraction(len(tokens&ref),len(tokens|ref)),rid) for rid,ref in references.items()];matches=sorted([x for x in scores if x[0]>=Fraction(threshold,10000)],reverse=True)
                    if not matches:expected.append([fam,q,'','','',0,0,'no_match_above_threshold']);continue
                    best=matches[0][0];ties=sum(score==best for score,_ in matches);expected.append([fam,q,matches[0][1] if ties==1 else '',roundbp(best),roundbp(matches[1][0]) if len(matches)>1 else '',len(matches),ties,'unique_review_candidate' if ties==1 else 'ambiguous_review_required'])
            rng.shuffle(rows);actual=run(rows,'random');self.assertEqual(actual,[[str(v) for v in x] for x in expected]);rng.shuffle(rows);self.assertEqual(run(rows,'reverse'),actual)
            cases=[['reference','A','R1','Écrou acier',''],['reference','A','R2','ACIER ecrou',''],['query','A','Q','acier écrou',10000],['query','B','Q','ecrou acier',1]]
            self.assertEqual(run(cases,'accent'),[['A','Q','','10000','10000','2','2','ambiguous_review_required'],['B','Q','','','','0','0','no_reference_family']])
            for i,bad in enumerate([[cases[0],cases[0]], [['query','A','Q','vis',0]], [['reference','A','R','---','']], [['reference','A','R','vis',1]], [['query','A','Q','a'*201,1]]]):run(bad,f'invalid{i}',False)
            dense,expected=independent_workload('label_review',4);start=time.perf_counter();self.assertEqual(run(dense,'dense'),[[str(v) for v in row] for row in expected]);print('Label review 20 000 rows local milliseconds',round((time.perf_counter()-start)*1000),flush=True)
            # Refuse the full file instead of truncating candidate comparisons.
            over=[['reference','A',f'R{i}','common',''] for i in range(2300)]+[['query','A',f'Q{i}','common',1] for i in range(2300)]
            run(over,'overbudget',False)

class ExactAttributeAgreementTests(unittest.TestCase):
    def test_paired_agreement_exact_reference(self):
        import csv,random,subprocess,sys,tempfile,time
        from fractions import Fraction
        from decimal import Decimal,localcontext,ROUND_HALF_UP
        from pathlib import Path
        from build_utilities import CURATED_WORKFLOWS,source
        from pilot_qualification import independent_workload
        h,o,_,_,body=CURATED_WORKFLOWS['QUALITY-EXACT-ATTRIBUTE-AGREEMENT']
        def rnd(f):
            with localcontext() as ctx:
                ctx.prec=60
                return int((Decimal(f.numerator)*1000000/Decimal(f.denominator)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
        def oracle(batch,obs):
            n=len(obs);labels=sorted({v for pair in obs for v in pair});res=[]
            for a in labels:
                for b in labels:
                    c=obs.count((a,b))
                    if c:res.append([batch,'cell',a,b,c,'','','','','','agreement_cell' if a==b else 'disagreement_cell'])
            same=sum(a==b for a,b in obs);po=Fraction(same,n);pe=Fraction(sum(a==d for a,b in obs for c,d in obs),n*n)
            status='insufficient_pairs' if n<2 else 'undefined_chance_agreement' if pe==1 else 'descriptive_agreement'
            res.append([batch,'summary','','',n,same,n-same,rnd(po),rnd(pe),rnd((po-pe)/(1-pe)) if n>=2 and pe!=1 else '',status])
            return res
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();app=root/'app.py';app.write_text(source(h,o,body),encoding='utf8')
            def run(rows,name,ok=True):
                inp=root/(name+'-in.csv');outp=root/(name+'-out.csv')
                with inp.open('w',newline='',encoding='utf8') as stream:csv.writer(stream).writerows([h.split(',')]+rows)
                p=subprocess.run([sys.executable,'-I',str(app),str(inp),str(outp)],capture_output=True,timeout=60)
                if not ok:self.assertNotEqual(p.returncode,0);self.assertFalse(outp.exists());return
                self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'))
                with outp.open(newline='',encoding='utf8') as stream:return list(csv.reader(stream))[1:]
            rng=random.Random(159);cases={'A':[('X','X')]*5,'B':[('X','Y'),('Y','X')],'C':[('X','Y')],'D':[('X','X'),('Y','Y')]}
            for i in range(150):cases[f'R{i:03d}']=[(rng.choice('ABCD'),rng.choice('ABCD')) for j in range(rng.randrange(1,35))]
            rows=[[g,f'S{i}',a,b] for g,obs in cases.items() for i,(a,b) in enumerate(obs)];rng.shuffle(rows)
            expected=[[str(v) for v in x] for g,obs in sorted(cases.items()) for x in oracle(g,obs)]
            actual=run(rows,'random');self.assertEqual(actual,expected);rng.shuffle(rows);self.assertEqual(run(rows,'reverse'),actual)
            dense,expected=independent_workload('attribute_agreement',4);start=time.perf_counter();self.assertEqual(run(dense,'dense'),[[str(v) for v in x] for x in expected]);print('Paired agreement 20000 rows local milliseconds',round((time.perf_counter()-start)*1000),flush=True)
            for i,bad in enumerate([[['A','S','X','Y'],['A','S','Y','X']],[['A','S','','Y']],[['A','S','X','Y Z']], [['A',f'S{j}',f'X{j}','Y'] for j in range(51)]]):run(bad,f'invalid{i}',False)
