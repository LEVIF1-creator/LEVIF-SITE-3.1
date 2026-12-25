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
            self.assertEqual(discovery.register_researched_needs(db)['new_candidates'],2)
            self.assertEqual(discovery.register_researched_needs(db)['new_candidates'],0)
            self.assertEqual(discovery.design_source_counts(db),{'occupation_contexts':0,'other_catalogue_descriptions':0,'researched_needs':2})
            self.assertEqual(discovery.route_contracts(db)['new_contracts'],2)
            self.assertEqual(innovation.evaluate_pending(db,root)['fixture_passed'],2)
            self.assertEqual(innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],2)
            self.assertEqual(sorted(discovery.public_specific_occupations(db).values()),[['H2206'],['N4105']])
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
