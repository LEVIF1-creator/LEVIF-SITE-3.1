import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import pilot_qualification as p

class PilotQualificationTests(unittest.TestCase):
    def make(self,state):
        sku="FLUX-PY-INNOV-"+"A"*64
        target=state/"output"/"utilities"/(sku+".zip")
        target.parent.mkdir(parents=True)
        code=b"print('PRIVATE FIXTURE CONTENT')"
        with zipfile.ZipFile(target,"w") as z:
            z.writestr("app.py",code)
            z.writestr("README.txt","private text")
        digest=hashlib.sha256(target.read_bytes()).hexdigest()
        cfg=state/"pilot.json"
        cfg.write_text(json.dumps({"schema":1,"sku":sku,"sha256":digest}))
        evidence={"sha256":digest,"bytes":target.stat().st_size,"runtime_fixture_passed":True,
            "archive_integrity_passed":True,"syntax_checked":True,"privacy_screen_passed":True,
            "documentation_present":True,"license_file_present":False,"windows_launcher":False,
            "runtime_checks":list(p.CHECKS)}
        queue={"schema":1,"items":[{"sku":sku,"status":"functional_candidate_business_review_required",
            "archive_digests":[digest],"sale_enabled":False,"evidence":[evidence]}]}
        (state/"qualification-queue.json").write_text(json.dumps(queue))
        return cfg,target,digest,code,queue

    def test_exact_hash_and_flags_not_raw_content(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            cfg,target,digest,code,queue=self.make(state)
            with patch.object(p,"PILOT_FILE",cfg):
                receipt=p.receipt(state,123)
            self.assertEqual(receipt["status"],"exact_technical_evidence")
            self.assertEqual(receipt["sha256"],digest)
            self.assertEqual(receipt["source_sha256"],hashlib.sha256(code).hexdigest())
            self.assertEqual(receipt["flags"],[True,True,True,True,True,False,False])
            self.assertEqual(receipt["checks"],[True]*6)
            self.assertNotIn("PRIVATE",json.dumps(receipt))
            self.assertNotIn("private text",json.dumps(receipt))
            self.assertNotIn(str(target),json.dumps(receipt))

    def test_exact_cipher_receipt_no_key_or_content_transmitted(self):
        import zlib
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            cfg,target,digest,code,queue=self.make(state)
            sku=target.stem
            ident=hashlib.sha256(json.dumps([sku,"v1",digest],separators=(",",":")).encode()).hexdigest()
            encrypted=state/"commerce-staging"/"encrypted"
            encrypted.mkdir(parents=True)
            file=ident+".fluxenc";obj=encrypted/file
            # A local receipt binds the ciphertext hash/length; the crypto
            # engine's existing tests separately verify actual GCM readback.
            obj.write_bytes(b"FLUXENC1"+b"x"*(target.stat().st_size+28))
            cipher=hashlib.sha256(obj.read_bytes()).hexdigest()
            proof={"format":"FLUXENC1","sku":sku,"version":"v1","sha256":digest,"encryptedSha256":cipher,
                "bytes":obj.stat().st_size,"file":file,"paymentEnabled":False}
            (encrypted/(ident+".json")).write_text(json.dumps(proof))
            (state/"sales-status.json").write_text(json.dumps({"encrypted_staging":{"counts":{"encrypted":20,"verified_existing":1,"queued":4,"deferred":0}}}))
            import factory_control
            with patch.object(p,"PILOT_FILE",cfg),patch.object(factory_control,"private_staging_root",return_value=(state/"commerce-staging","test_fixture")):
                report=p.receipt(state,123)
                self.assertEqual(report["cipher_status"],"exact_local_receipt")
                self.assertEqual(report["cipher_sha256"],cipher)
                self.assertEqual(report["cipher_bytes"],target.stat().st_size+36)
                self.assertEqual(report["cipher_batch"],[20,1,4,0])
                self.assertFalse(report["provenance"]["compiler_match"])
                self.assertLessEqual(len(zlib.compress(json.dumps(report,separators=(",",":")).encode(),9)),446)
                self.assertNotIn(str(encrypted),json.dumps(report))
                obj.write_bytes(b"FLUXENC1"+b"y"*(target.stat().st_size+28))
                after=p.receipt(state,124)
                self.assertEqual(after["cipher_status"],"cipher_conflict")
                self.assertNotIn("cipher_sha256",after)

    def test_compiler_provenance_matches_read_only_approved_contract(self):
        import sqlite3,build_utilities,titan_innovation
        from contextlib import closing
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            spec={"kind":"audit","checks":["date_order","reference_match"]}
            raw=json.dumps(spec,sort_keys=True,separators=(",",":"))
            key=hashlib.sha256(raw.encode()).hexdigest()
            sku="FLUX-PY-INNOV-"+key.upper()
            header,columns,fixture,expected,body=titan_innovation.COMPILERS["audit"](spec)
            code=build_utilities.source(header,columns,body).encode("utf8")
            with closing(sqlite3.connect(state/"titan-queue.db")) as db:
                db.execute("CREATE TABLE innovation_needs(id TEXT,contract TEXT,status TEXT)")
                db.execute("INSERT INTO innovation_needs VALUES(?,?,?)",(key,raw,"design_approved"));db.commit()
            proof=p.source_provenance(state,sku,code)
            self.assertEqual(proof,{"stdlib_only":True,"compiler_match":True,"approved_contract":True})
            self.assertFalse(p.source_provenance(state,sku,code+b"\nimport nonexistent_external_package")["compiler_match"])
            self.assertFalse(p.source_provenance(state,sku,code+b"\nimport nonexistent_external_package")["stdlib_only"])

    def test_profession_pilot_independent_quality_controls(self):
        # Review the exact compiler output in memory and exercise it against
        # synthetic input. No production ZIP or catalogue entry is created.
        import csv,sys,subprocess
        import titan_innovation,build_utilities
        spec={"kind":"curated","workflow":"ECOM-BASKET-LINE-RECONCILIATION"}
        key=hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        self.assertEqual(key,"1b8895b0a4e999f326b89b398d370a5a22dbc38dc73886d8a1f5ac3b57a90e06")
        header,columns,fixture,expected,body=titan_innovation.COMPILERS["curated"](spec)
        code=build_utilities.source(header,columns,body)
        self.assertEqual(hashlib.sha256(code.encode()).hexdigest(),"909ec8157a5953ffd428a1bd8b8818e8a7797946d3d56958bc29d824bc3231ee")
        with tempfile.TemporaryDirectory() as root:
            state=Path(root);app=state/"app.py";app.write_bytes(code.encode())
            def run(name,rows,expected_ok,expected_rows=None,encoding="utf-8"):
                src=state/(name+".csv");dst=state/(name+"-out.csv")
                src.write_text(header+"\n"+rows,encoding=encoding)
                res=subprocess.run([sys.executable,"-I",str(app),str(src),str(dst)],capture_output=True,timeout=10)
                if expected_ok:
                    self.assertEqual(res.returncode,0,name)
                    with dst.open(newline="",encoding="utf8") as f:self.assertEqual(list(csv.reader(f)),[columns.split(",")]+expected_rows,name)
                else:
                    self.assertNotEqual(res.returncode,0,name)
                    self.assertFalse(dst.exists(),name)
            run("fixture",fixture,True,expected)
            run("bom",fixture,True,expected,encoding="utf-8-sig")
            run("empty","",True,[])
            run("duplicate","A,1,1,100,0,0,0,100\nA,1,1,100,0,0,0,100\n",False)
            run("inconsistent_total","A,1,1,100,0,0,0,100\nA,2,1,100,0,0,0,101\n",False)
            run("formula_id","=1+1,1,1,100,0,0,0,100\n",False)
            run("zero_units","A,1,0,100,0,0,0,0\n",False)
            run("over_discount","A,1,1,100,0,0,101,0\n",False)
            run("integer_bound","A,1,1,1000000000001,0,0,0,0\n",False)
            run("missing_cell","A,1,1,100,0,0,0\n",False)
            run("extra_cell","A,1,1,100,0,0,0,100,x\n",False)
            run("whitespace_formula","  =1+1,1,1,100,0,0,0,100\n",False)
            run("multi_order","X,1,3,200,30,40,50,720\nX,2,1,100,30,40,50,720\n",True,[["X","2","700","720","720","0","match"]])
            src=state/"fixture.csv";dst=state/"fixture-out.csv";before=dst.read_bytes()
            res=subprocess.run([sys.executable,"-I",str(app),str(src),str(dst)],capture_output=True,timeout=10)
            self.assertNotEqual(res.returncode,0);self.assertEqual(dst.read_bytes(),before)
            huge=state/"huge.csv"
            with huge.open("wb") as fd:fd.truncate(32*1024**2+1)
            dst=state/"huge-out.csv"
            res=subprocess.run([sys.executable,"-I",str(app),str(huge),str(dst)],capture_output=True,timeout=10)
            self.assertNotEqual(res.returncode,0);self.assertFalse(dst.exists())
            run("bounded_rows","".join(f"A{i},1,1,100,0,0,0,100\n" for i in range(100001)),False)

    def test_conflict_and_modified_archive_fail_closed(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root).resolve()
            cfg,target,digest,code,queue=self.make(state)
            queue["items"][0]["archive_digests"].append("b"*64)
            (state/"qualification-queue.json").write_text(json.dumps(queue))
            with patch.object(p,"PILOT_FILE",cfg):
                self.assertEqual(p.receipt(state)["status"],"evidence_pending")
                with zipfile.ZipFile(target,"a") as z:z.writestr("other","modified")
                self.assertEqual(p.receipt(state)["status"],"digest_mismatch")
                target.unlink()
                self.assertIsNone(p.receipt(state))
    def test_v64_exact_product_qualification_workload_and_receipt(self):
        import sqlite3,build_utilities,titan_innovation,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();out=state/'output'/'utilities';out.mkdir(parents=True)
            profiles=[]
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:
                for name,workflow,key,_ in p.PRODUCT_PROFILES[:3]:
                    actual=titan_innovation.intake(db,{'kind':'curated','workflow':workflow,'evidence':'synthetic acceptance fixture'})
                    self.assertEqual(actual,key.lower())
                    db.execute("UPDATE innovation_needs SET status='design_approved' WHERE id=?",(actual,));db.commit()
                    sku='FLUX-PY-INNOV-'+key
                    build_utilities.build_one(out,sku,build_utilities.CURATED_WORKFLOWS[workflow])
                    digest=hashlib.sha256((out/(sku+'.zip')).read_bytes()).hexdigest()
                    profiles.append((name,workflow,key,digest))
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with patch.object(p,'PRODUCT_PROFILES',tuple(profiles)),patch.object(factory_control,'resource_snapshot',return_value=resources):
                for n in range(1,4):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123)
                    self.assertEqual(len(proof['receipts']),n)
                    self.assertTrue(all(r[2] in (5000,10000) and r[3]==5000 and r[5]==6 for r in proof['receipts']))
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertNotIn(str(state),json.dumps(proof))
                before=(state/'product-qualification.json').read_bytes()
                p.qualify_one_product(state,factory_control.defaults());self.assertEqual((state/'product-qualification.json').read_bytes(),before)
                stress=p.product_stress_snapshot(state,123)
                self.assertEqual((stress['passed'],stress['failed'],stress['expected'],stress['rows'],stress['results']),(1,0,3,40000,20000))
                self.assertEqual(stress['last'][:4],['basket',profiles[0][3],40000,20000])
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                self.assertNotIn(str(state),json.dumps(stress))
                # A changed ZIP is never represented by the old positive receipt.
                path=out/('FLUX-PY-INNOV-'+profiles[0][2]+'.zip');path.write_bytes(path.read_bytes()+b'changed')
                proof=p.product_quality_snapshot(state,124)
                self.assertEqual(len(proof['receipts']),2)
                self.assertNotIn(profiles[0][3],json.dumps(proof))
                self.assertIsNone(p.product_stress_snapshot(state,124))
                with patch.object(factory_control,'resource_snapshot',return_value=dict(resources,available_memory_bytes=1)),patch.object(p,'verify_exact_product') as verify:
                    p.qualify_one_product(state,factory_control.defaults());verify.assert_not_called()

    def test_fourfold_workloads_are_bounded_and_stable(self):
        for name,*_ in p.PRODUCT_PROFILES:
            baseline,_=p.independent_workload(name)
            stress,oracle=p.independent_workload(name,4)
            self.assertEqual(len(stress),4*len(baseline),name)
            self.assertLessEqual(len(stress),40000,name)
            self.assertTrue(oracle,name)
        _,expected=p.independent_workload('retail',4)
        self.assertEqual([x[0] for x in expected],sorted(x[0] for x in expected))
        for bad in (0,2,True,100):
            with self.assertRaises(ValueError):p.independent_workload('basket',bad)

    def test_v65_second_and_third_cohorts_preserve_first_receipts(self):
        import sqlite3,build_utilities,titan_innovation,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();out=state/'output'/'utilities';out.mkdir(parents=True)
            profiles=list(p.PRODUCT_PROFILES[:3])
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:
                for name,workflow,key,_ in p.PRODUCT_PROFILES[3:10]:
                    actual=titan_innovation.intake(db,{'kind':'curated','workflow':workflow,'evidence':'synthetic acceptance fixture'})
                    self.assertEqual(actual,key.lower())
                    db.execute("UPDATE innovation_needs SET status='design_approved' WHERE id=?",(actual,));db.commit()
                    sku='FLUX-PY-INNOV-'+key
                    build_utilities.build_one(out,sku,build_utilities.CURATED_WORKFLOWS[workflow])
                    digest=hashlib.sha256((out/(sku+'.zip')).read_bytes()).hexdigest()
                    profiles.append((name,workflow,key,digest))
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in profiles[:3]}
            factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
            with patch.object(p,'PRODUCT_PROFILES',tuple(profiles)),patch.object(factory_control,'resource_snapshot',return_value=resources):
                for n in range(1,8):
                    p.qualify_one_product(state,factory_control.defaults())
                    a=p.product_quality_snapshot(state,123,1);b=p.product_quality_snapshot(state,123,2)
                    results=(a or {}).get('receipts',[])+(b or {}).get('receipts',[])
                    self.assertEqual(len(results),n)
                    self.assertTrue(all(r[2]==5000 and r[5]==6 for r in results))
                    for proof in (a,b):
                        if proof is not None:self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                current=json.loads((state/'product-qualification.json').read_text())['products']
                self.assertEqual({name:current[name] for name in first},first)
                self.assertEqual(len(a['receipts']),3);self.assertEqual(len(b['receipts']),4)
                self.assertEqual(p.product_quality_snapshot(state,123,9),None)

    def test_v66_fourth_and_fifth_cohorts_preserve_existing_receipts(self):
        import sqlite3,build_utilities,titan_innovation,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();out=state/'output'/'utilities';out.mkdir(parents=True)
            profiles=list(p.PRODUCT_PROFILES[:10])
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:
                for name,workflow,key,_ in p.PRODUCT_PROFILES[10:17]:
                    actual=titan_innovation.intake(db,{'kind':'curated','workflow':workflow,'evidence':'synthetic acceptance fixture'})
                    self.assertEqual(actual,key.lower())
                    db.execute("UPDATE innovation_needs SET status='design_approved' WHERE id=?",(actual,));db.commit()
                    sku='FLUX-PY-INNOV-'+key
                    build_utilities.build_one(out,sku,build_utilities.CURATED_WORKFLOWS[workflow])
                    digest=hashlib.sha256((out/(sku+'.zip')).read_bytes()).hexdigest()
                    profiles.append((name,workflow,key,digest))
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in profiles[:10]}
            factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
            with patch.object(p,'PRODUCT_PROFILES',tuple(profiles)),patch.object(factory_control,'resource_snapshot',return_value=resources):
                for n in range(1,8):
                    p.qualify_one_product(state,factory_control.defaults())
                    a=p.product_quality_snapshot(state,123,3);b=p.product_quality_snapshot(state,123,4)
                    results=(a or {}).get('receipts',[])+(b or {}).get('receipts',[])
                    self.assertEqual(len(results),n)
                    self.assertTrue(all(r[2]==5000 and r[5]==6 for r in results))
                    for proof in (a,b):
                        if proof is not None:self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                current=json.loads((state/'product-qualification.json').read_text())['products']
                self.assertEqual({name:current[name] for name in first},first)
                self.assertEqual(len(a['receipts']),3);self.assertEqual(len(b['receipts']),4)
                self.assertEqual(p.product_quality_snapshot(state,123,9),None)

    def test_v67_new_products_bind_to_real_built_task_before_qualification(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[17:20];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    actual=titan_innovation.intake(db,{'kind':'curated','workflow':workflow,'evidence':'synthetic acceptance fixture'});self.assertEqual(actual,key.lower())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:17]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,5);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('reverse',5000,3000,6),('facing',5000,2500,6),('waves',5000,5000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,5)['receipts']),2)

    def test_v68_new_products_bind_to_real_built_task_before_qualification(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[20:23];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    actual=titan_innovation.intake(db,{'kind':'curated','workflow':workflow,'evidence':'synthetic acceptance fixture'});self.assertEqual(actual,key.lower())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:20]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,6);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('density',5000,5000,6),('quotes',5000,3000,6),('waitlist',5000,5000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,6)['receipts']),2)

    def test_v78_new_products_bind_to_real_built_task_before_qualification(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[23:26];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    actual=titan_innovation.intake(db,{'kind':'curated','workflow':workflow,'evidence':'synthetic acceptance fixture'});self.assertEqual(actual,key.lower())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:23]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,7);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('portfolio',5000,3000,6),('buffer',5000,3250,6),('followup',5000,5000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,7)['receipts']),2)

    def test_v88_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[26:29];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[26:29]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["E1120","N1209","N1209"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:26]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,8);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('carton_fit',6000,4000,6),('tag_structure',5000,5000,6),('cycle_round',5000,5000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,8)['receipts']),2)
    def test_v89_invalid_inputs_and_boundary_cases(self):
        import build_utilities,csv,subprocess,sys
        from pathlib import Path
        fixtures={
            'LOGISTICS-FEFO-LOT-ALLOCATION':[
                [['lot','L','S','EA','2027-01-03',1,'unknown']],
                [['request','R','S','EA','2027-01-02',1,'yes']],
                [['lot','L','S','EA','2027-01-03',0,'yes']]],
            'TRANSLATION-APPROVED-MEMORY':[
                [['memory','M','fr','en','bonjour','=1+1','yes']],
                [['memory','M','fr','fr','bonjour','hello','yes']],
                [['request','R','fr','en','bonjour','already filled','']]],
            'SALES-QUOTE-ORDER-RECONCILIATION':[
                [['order','P','L','S','eur',1,5]],
                [['quote','P','L','S','EUR',0,5]],
                [['quote','P','L','S','EUR',1,5],['quote','P','L','S','EUR',1,6]]]
        }
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,(name,invalid) in enumerate(fixtures.items()):
                header,columns,fixture,expected,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/f'app{i}.py';app.write_text(build_utilities.source(header,columns,body),encoding='utf8')
                for j,rows in enumerate(invalid):
                    src=root/f'in{i}-{j}.csv';dst=root/f'out{i}-{j}.csv'
                    with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([header.split(',')]+rows)
                    ret=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                    self.assertNotEqual(ret.returncode,0);self.assertFalse(dst.exists())

    def test_v89_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[29:32];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[29:32]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["D1401","E1120","N1209"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:29]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,9);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('fefo',5000,3000,6),('memory',7000,3000,6),('order_match',6000,4000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,9)['receipts']),2)

    def test_v91_invalid_inputs_and_boundary_cases(self):
        import build_utilities,csv,subprocess,sys
        from pathlib import Path
        fixtures={
            'LOGISTICS-RETURNABLE-SUPPORT-LEDGER':[
                [['opening','A','P','PAL','2026-01-01',1],['opening','B','P','PAL','2026-01-02',1]],
                [['issued','A','P','PAL','2026-01-02',0]],
                [['received','A','P','PAL','bad',1]]],
            'TRANSLATION-LINGUISTIC-COVERAGE':[
                [['expected','A','S','EN'],['expected','B','S','en']],
                [['expected','A','S','en'],['delivered','A','S','en']],
                [['delivered','A','S','=1']]],
            'PRINT-SHEET-RESERVE-ALLOCATION':[
                [['stock','A','P','SHEET','2026-01-01',1,1]],
                [['job','A','P','SHEET','2026-01-01',0,1]],
                [['job','A','P','SHEET','2026-01-01',1,0],['job','A','P','SHEET','2026-01-01',1,0]]]
        }
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,(name,invalid) in enumerate(fixtures.items()):
                header,columns,fixture,expected,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/f'app{i}.py';app.write_text(build_utilities.source(header,columns,body),encoding='utf8')
                for j,rows in enumerate(invalid):
                    src=root/f'in{i}-{j}.csv';dst=root/f'out{i}-{j}.csv'
                    with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([header.split(',')]+rows)
                    ret=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                    self.assertNotEqual(ret.returncode,0);self.assertFalse(dst.exists())

    def test_v91_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[32:35];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[32:35]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["E1120","E1308","N1209"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:32]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,10);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('support_ledger',5000,2000,6),('coverage',5000,3000,6),('print_reserve',5000,4000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,10)['receipts']),2)

    def test_v93_invalid_inputs_and_boundary_cases(self):
        import build_utilities,csv,subprocess,sys
        from pathlib import Path
        fixtures={
            'RENTAL-GROUP-DUAL-CAPACITY':[
                [['crew','A','2026-04-01T10:00Z','CAM',0,10,0]],
                [['request','A','2026-04-01T10:00Z','CAM',0,10,1]],
                [['stock','A','2026-04-01T10:00Z','CAM',2,0,0],['stock','B','2026-04-01T10:00Z','CAM',2,0,0]]],
            'CONSTRUCTION-LOT-COST-PROJECTION':[
                [['budget','A','P','EUR',1],['budget','B','P','EUR',2]],
                [['paid','A','P','EUR',1],['committed','A','P','EUR',2]],
                [['paid','A','P','EUR',-1]]],
            'ARCHITECTURE-OFFER-SCOPE-COMPARABILITY':[
                [['required','P','S','A','EA','EUR',1,0]],
                [['bid','P','S','A','EA','EUR',0,1]],
                [['bid','P','S','A','EA','EUR',1,1],['bid','P','S','A','EA','USD',1,1]]]
        }
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,(name,invalid) in enumerate(fixtures.items()):
                header,columns,fixture,expected,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/f'app{i}.py';app.write_text(build_utilities.source(header,columns,body),encoding='utf8')
                for j,rows in enumerate(invalid):
                    src=root/f'in{i}-{j}.csv';dst=root/f'out{i}-{j}.csv'
                    with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([header.split(',')]+rows)
                    ret=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                    self.assertNotEqual(ret.returncode,0);self.assertFalse(dst.exists())

    def test_v93_shared_crew_scope_and_budget_currency_boundaries(self):
        import build_utilities,csv,subprocess,sys
        cases={
            'RENTAL-GROUP-DUAL-CAPACITY':(
                [['stock','A','2026-04-01T10:00Z','CAM',2,0,0],['stock','B','2026-04-01T10:00Z','MIC',2,0,0],['crew','C','2026-04-01T10:00Z','',0,10,0],['request','R1','2026-04-01T10:00Z','CAM',1,7,0],['request','R2','2026-04-01T10:00Z','MIC',1,4,0],['request','R3','2026-04-01T10:00Z','LENS',1,1,0]],
                [['R1','2026-04-01T10:00Z','CAM',1,7,1,3,'proposed'],['R2','2026-04-01T10:00Z','MIC',1,4,2,3,'crew_short'],['R3','2026-04-01T10:00Z','LENS',1,1,'',3,'missing_capacity']]),
            'CONSTRUCTION-LOT-COST-PROJECTION':(
                [['budget','B','L','EUR',100],['budget','C','L','USD',20],['paid','P','L','EUR',100],['committed','D','L','USD',21]],
                [['L','EUR',100,100,0,0,100,0,'within_budget'],['L','USD',20,0,21,0,21,-1,'over_budget']]),
            'ARCHITECTURE-OFFER-SCOPE-COMPARABILITY':(
                [['required','P','','A','EA','EUR',1,0],['required','Q','','A','EA','EUR',1,0],['bid','P','S','A','EA','EUR',1,5],['bid','P','S','B','EA','EUR',1,1]],
                [['P','S',1,2,0,1,0,'EUR','','review_scope'],['Q','',1,0,1,0,0,'','','no_bid']])
        }
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,(name,(rows,expected)) in enumerate(cases.items()):
                header,columns,fixture,original,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/f'app{i}.py';app.write_text(build_utilities.source(header,columns,body),encoding='utf8')
                src=root/f'in{i}.csv';dst=root/f'out{i}.csv'
                with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([header.split(',')]+rows)
                ret=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                self.assertEqual(ret.returncode,0,ret.stderr)
                with dst.open(encoding='utf8',newline='') as f:self.assertEqual(list(csv.reader(f)),[columns.split(',')]+[[str(v) for v in row] for row in expected])

    def test_v93_sparse_offers_do_not_rescan_entire_scope(self):
        import build_utilities,csv,subprocess,sys
        h,c,fixture,original,body=build_utilities.CURATED_WORKFLOWS['ARCHITECTURE-OFFER-SCOPE-COMPARABILITY']
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);app=root/'app.py';src=root/'in.csv';dst=root/'out.csv'
            app.write_text(build_utilities.source(h,c,body),encoding='utf8')
            with src.open('w',encoding='utf8',newline='') as f:
                w=csv.writer(f);w.writerow(h.split(','))
                for i in range(10000):w.writerow(['required','P','',f'L{i:05d}','EA','EUR',1,0])
                for i in range(10000):w.writerow(['bid','P',f'S{i:05d}',f'L{i:05d}','EA','EUR',1,100])
            proc=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
            self.assertEqual(proc.returncode,0,proc.stderr)
            with dst.open(encoding='utf8',newline='') as f:actual=list(csv.reader(f))
            self.assertEqual(actual,[c.split(',')]+[['P',f'S{i:05d}','10000','1','9999','0','0','EUR','','review_scope'] for i in range(10000)])

    def test_v93_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[35:38];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[35:38]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["D1234","F1101","F1205"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:35]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,11);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('rental_group',5000,3000,6),('budget_lot',5000,2000,6),('bid_scope',5000,2000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,11)['receipts']),2)

    def test_v97_professional_edge_cases_and_invalid_inputs(self):
        import csv,sys,subprocess,build_utilities
        good={
            'HOTEL-DAILY-PICKUP-MONITOR':([
                ['target','2026-04-04','DBL','',0,0],['previous','2026-04-04','DBL','2026-04-01',6,0],['current','2026-04-04','DBL','2026-04-02',6,0],['target','2026-04-04','SGL','',0,1]],
                [['2026-04-04','DBL','2026-04-01','2026-04-02',6,6,0,0,0,'meets_target'],['2026-04-04','SGL','','','','','',1,'','missing_snapshot']],
                [[['previous','2026-04-04','DBL','2026-04-02',6,0],['current','2026-04-04','DBL','2026-04-01',6,0]], [['target','2026-04-04','DBL','',0,2],['target','2026-04-04','DBL','',0,3]], [['current','2026-04-04','DBL','2026-04-05',6,0]]]),
            'COMMUNICATION-REVISION-REVIEW-CIRCUIT':([
                ['expected','C','R2','A','E1'],['recorded','C','R2','A','D1'],['recorded','C','R1','A','D2'],['expected','C','R2','B','E2'],['recorded','X','R1','Z','D3']],
                [['C','R2','A','yes',1,1,'recorded'],['C','R2','B','yes',0,0,'missing_review'],['X','','Z','no',0,1,'missing_circuit']],
                [[['expected','C','R2','A','E1'],['expected','C','R1','B','E2']], [['recorded','C','R2','A','D'],['recorded','C','R2','B','D']], [['expected','C','R2','A','E1'],['expected','C','R2','A','E2']]]),
            'RETAIL-SHRINKAGE-ATTRIBUTION':([
                ['expected','R','E','A','EA',5],['count','R','C','A','EA',7],['identified','R','I','A','EA',2],['expected','R','F','A','BOX',5],['count','R','D','A','BOX',7]],
                [['R','A','BOX',5,7,0,0,0,0,2,'surplus'],['R','A','EA',5,7,2,0,0,2,2,'declared_exceeds_loss']],
                [[['expected','R','E','A','EA',5],['expected','R','F','A','EA',5]], [['count','R','C','A','EA',7],['identified','R','C','A','EA',1]], [['identified','R','I','A','EA',-1]]])}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for name,(rows,expected,invalid) in good.items():
                h,c,_,_,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/(name+'.py');app.write_text(build_utilities.source(h,c,body),encoding='utf8')
                def run(rows,suffix):
                    src=root/(name+suffix+'.csv');dst=root/(name+suffix+'-out.csv')
                    with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([h.split(',')]+rows)
                    q=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                    return q,dst
                q,dst=run(rows,'good');self.assertEqual(q.returncode,0,q.stderr)
                with dst.open(encoding='utf8',newline='') as f:self.assertEqual(list(csv.reader(f)),[c.split(',')]+[[str(v) for v in x] for x in expected])
                for i,bad in enumerate(invalid):
                    q,dst=run(bad,str(i));self.assertNotEqual(q.returncode,0);self.assertFalse(dst.exists())

    def test_v97_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[38:41];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[38:41]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["D1502","E1109","G1411"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:38]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,12);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('hotel_pickup',5000,2000,6),('review_circuit',5000,2000,6),('shrinkage',5000,2000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,12)['receipts']),2)

    def test_v99_profession_boundaries(self):
        import build_utilities,csv,subprocess,sys
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def run(name,rows,expected=None):
                index=len(list(root.glob('input-*.csv')));h,c,_,_,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/'app.py';app.write_text(build_utilities.source(h,c,body),encoding='utf8')
                src=root/f'input-{index}.csv';dst=root/f'out-{index}.csv'
                with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([h.split(',')]+rows)
                proc=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                if expected is None:
                    self.assertNotEqual(proc.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(proc.returncode,0,proc.stderr)
                with dst.open(encoding='utf8',newline='') as f:self.assertEqual(list(csv.reader(f)),[c.split(',')]+[[str(v) for v in x] for x in expected])
            name='MANUFACTURING-OPERATION-DEPENDENCY-AUDIT'
            run(name,[['operation','O','A','','done'],['operation','O','B','','pending'],['operation','O','C','','pending'],['dependency','O','A','B',''],['dependency','O','B','A',''],['dependency','O','C','B',''],['operation','P','A','','pending'],['dependency','P','A','Z','']],
                [['O','A','done',1,0,1,0,'cycle_or_downstream'],['O','B','pending',1,0,0,0,'cycle_or_downstream'],['O','C','pending',1,0,1,0,'cycle_or_downstream'],['P','A','pending',1,1,0,0,'missing_predecessor'],['P','Z','',0,0,0,0,'missing_operation']])
            run(name,[['operation','O','A','','done'],['operation','O','A','','pending']]);run(name,[['dependency','O','A','B',''],['dependency','O','A','B','']]);run(name,[['operation','O','A','','launch']])
            run(name,[['operation','O','A','','done'],['dependency','O','A','A','']],[['O','A','done',1,0,0,0,'cycle_or_downstream']])
            # Long chain must remain iterative and propagate a contradictory completed predecessor.
            chain=[['operation','CHAIN',f'V{k:04d}','','pending' if k==0 else 'done'] for k in range(4000)]
            chain.extend([['dependency','CHAIN',f'V{k:04d}',f'V{k-1:04d}',''] for k in range(1,4000)])
            expected=[['CHAIN','V0000','pending',0,0,0,0,'ready'],['CHAIN','V0001','done',1,0,1,0,'state_conflict']]
            expected.extend([['CHAIN',f'V{k:04d}','done',1,0,0,1,'state_conflict'] for k in range(2,4000)])
            run(name,list(reversed(chain)),expected)
            name='LOGISTICS-TRANSIT-DELAY-DISPERSION'
            rows=[['policy','S','R','A','P','',10,9]]+[['observation','S','R','A',f'V{k}',k,'',''] for k in range(1,11)]
            rows.extend([['observation','S','R','B','OLD',999,'',''],['policy','T','R','A','EMPTY','',1,0]])
            run(name,list(reversed(rows)),[['S','R','A',10,0,1,5,9,10,9,0,'meets_target'],['S','R','B',1,0,'','','','','','','missing_policy'],['T','R','A',0,0,'','','','',0,'','insufficient_sample']])
            run(name,[['policy','S','R','A','P','',0,9]]);run(name,[['observation','S','R','A','V',-1,'','']]);run(name,[['observation','S','R','A','V',0,'',''],['observation','T','R','A','V',1,'','']])
            name='LOGISTICS-SCENARIO-COST-CROSSOVER'
            run(name,[['a','S','EA','EUR',0,2,0],['b','S','EA','EUR',0,9,0],['a','S','EA','USD',10,1,5],['b','T','EA','EUR',10,3,5]],
                [['S','EA','EUR',0,0,0,0,0,1,'integer_crossing'],['S','EA','USD','','','','','','','missing_scenario'],['T','EA','EUR','','','','','','','missing_scenario']])
            run(name,[['a','S','EA','EUR',1,2,3],['b','S','EA','EUR',1,2,4]]);run(name,[['a','S','EA','EUR',1,2,3],['a','S','EA','EUR',1,2,3]]);run(name,[['a','S','EA','EUR',-1,2,3]])

    def test_v99_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[41:44];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[41:44]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["H1403","N1301","N1301"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:41]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,13);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('operation_dependencies',5000,3000,6),('delay_dispersion',5000,1000,6),('scenario_crossover',5000,2500,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,13)['receipts']),2)

    def test_v103_profession_boundaries(self):
        import build_utilities,csv,subprocess,sys
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def run(name,rows,expected=None):
                index=len(list(root.glob('input-*.csv')));h,c,_,_,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/'app.py';app.write_text(build_utilities.source(h,c,body),encoding='utf8')
                src=root/f'input-{index}.csv';dst=root/f'out-{index}.csv'
                with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([h.split(',')]+rows)
                proc=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                if expected is None:
                    self.assertNotEqual(proc.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(proc.returncode,0,proc.stderr)
                with dst.open(encoding='utf8',newline='') as f:self.assertEqual(list(csv.reader(f)),[c.split(',')]+[[str(v) for v in x] for x in expected])
            name='PRINT-IMPOSITION-GEOMETRY-AUDIT'
            normal=['A','normal',100,70,0,0,0,0,20,30,0,0,0,0,5,2,10]
            rotated=['B','rotated',100,70,0,0,0,0,20,30,0,0,0,0,4,4,10]
            run(name,[rotated,normal],[['A','normal',100,70,20,30,5,2,10,10,0,0,0,'within_declared_geometry'],['B','rotated',100,70,30,20,3,3,9,16,20,10,6,'geometry_and_capacity_exceeded']])
            invalid=normal.copy();invalid[4]=100;run(name,[invalid]);run(name,[normal,normal]);invalid=normal.copy();invalid[6]=-1;run(name,[invalid])
            name='TRAVEL-SEASON-COVERAGE-MAP'
            run(name,[['horizon','P','FR','','2026-04-01','2026-04-03'],['season','P','FR','B','2026-04-01','2026-04-01'],['season','P','FR','A','2026-04-01','2026-04-02'],['season','P','FR','C','2026-04-02','2026-04-03'],['horizon','P','US','','9999-12-31','9999-12-31']],
                [['P','FR','2026-04-01','2026-04-01',1,2,'A','B','overlap'],['P','FR','2026-04-02','2026-04-02',1,2,'A','C','overlap'],['P','FR','2026-04-03','2026-04-03',1,1,'C','','covered'],['P','US','9999-12-31','9999-12-31',1,0,'','','gap']])
            run(name,[['season','P','FR','A','2026-04-01','2026-04-02']]);run(name,[['horizon','P','FR','','2026-04-01','2026-04-02'],['season','P','FR','A','2026-04-01','2026-04-03']]);run(name,[['horizon','P','FR','','2026-04-02','2026-04-01']])
            name='HOTEL-LINEN-DEMAND-CAPACITY'
            stamp='2026-04-01'
            rows=[['policy',stamp,'H','A','T','P1',0,0,3,1,0],['policy',stamp,'H','B','T','P2',0,0,0,0,0],['policy',stamp,'H','A','S','P3',0,0,2,0,0],['activity',stamp,'H','A','','A1',2,1,0,0,0],['activity',stamp,'H','B','','A2',1,0,0,0,0],['capacity',stamp,'H','','T','C',0,0,0,0,7]]
            run(name,rows,[[stamp,'H','S',2,1,0,'','','','','','incomplete_plan'],[stamp,'H','T',2,0,0,6,1,7,7,0,'sufficient']])
            run(name,rows[:-1],[[stamp,'H','S',2,1,0,'','','','','','incomplete_plan'],[stamp,'H','T',2,0,0,6,1,7,'','','missing_capacity']]);run(name,rows+[rows[0]]);run(name,[['activity',stamp,'H','A','','A1',1,0,0,0,0]])
            # Sparse categories × article grid must not allocate a dense matrix.
            sparse=[];n=2000
            for k in range(n):
                c=f'CAT{k:04d}';linen=f'L{k:04d}';sparse.extend([['policy',stamp,'BIG',c,linen,f'P{k:04d}',0,0,1,1,0],['activity',stamp,'BIG',c,'',f'A{k:04d}',1,0,0,0,0],['capacity',stamp,'BIG','',linen,f'C{k:04d}',0,0,0,0,10]])
            run(name,sparse,[[stamp,'BIG',f'L{k:04d}',n,n-1,0,'','','',10,'','incomplete_plan'] for k in range(n)])

    def test_v103_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[44:47];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[44:47]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["E1308","G1305","G1411"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:44]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,14);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('imposition_geometry',5000,5000,6),('season_coverage',5000,8000,6),('linen_demand',5000,1000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,14)['receipts']),2)

    def test_v106_profession_boundaries(self):
        import build_utilities,csv,subprocess,sys
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def run(name,rows,expected=None):
                index=len(list(root.glob('input-*.csv')));h,c,_,_,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/'app.py';app.write_text(build_utilities.source(h,c,body),encoding='utf8')
                src=root/f'input-{index}.csv';dst=root/f'out-{index}.csv'
                with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([h.split(',')]+rows)
                proc=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                if expected is None:
                    self.assertNotEqual(proc.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(proc.returncode,0,proc.stderr)
                with dst.open(encoding='utf8',newline='') as f:self.assertEqual(list(csv.reader(f)),[c.split(',')]+[[str(v) for v in x] for x in expected])
            name='WHOLESALE-MINIMUM-PACK-FEASIBILITY'
            run(name,[['A',1,0,9,0],['B',10**12,10**12,999999999999,10**12]],[['A',1,0,9,0,0,1,9,0,8,9,'insufficient_capacity'],['B',10**12,10**12,999999999999,10**12,0,1,1999999999998,999999999999,999999999998,999999999999,'insufficient_capacity']])
            run(name,[['B',10,0,0,10]]);run(name,[['A',0,0,1,10]]);run(name,[['A',1,0,1,10],['A',1,0,1,10]])
            name='LOGISTICS-PROVIDER-VOLUME-CONCENTRATION'
            run(name,[['total','R','KG','','T1',0],['volume','R','UNIT','A','V1',10],['total','R','BOX','','T2',10],['volume','R','BOX','A','V2',10]], [['R','BOX',10,10,1,1,1,10000,'A',10000,'complete'],['R','KG',0,0,0,'','','','','','no_volume'],['R','UNIT','',10,1,'','','','','','missing_scope_total']])
            run(name,[['total','R','BOX','','T1',1],['total','R','BOX','','T2',1]]);run(name,[['volume','R','BOX','','A',1]])
            name='ESTIMATE-ACTIVATED-OPTION-SCENARIO'
            run(name,[['base','S','EUR','B','','yes',1,100],['replace','S','EUR','R1','B','no',2,100],['add','S','EUR','A','','yes',1,25],['replace','S','USD','R2','B','yes',1,60]], [['S','EUR',1,1,100,25,125,0,0,'','','computed'],['S','USD',0,1,0,'','',1,0,'R2','','missing_base']])
            run(name,[['base','S','EUR','B','','yes',1,100],['remove','S','EUR','R','B','yes',1,0]]);run(name,[['base','S','EUR','B','','yes',1,100],['add','S','EUR','B','','yes',1,100]]);run(name,[['add','S','eur','A','','yes',1,10]])

    def test_v106_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[47:50];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[47:50]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["D1213","F1106","N1301"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:47]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,15);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('wholesale_packs',5000,5000,6),('provider_concentration',5000,1000,6),('estimate_options',5000,1000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,15)['receipts']),2)

    def test_v111_profession_boundaries(self):
        import build_utilities,csv,subprocess,sys
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def run(name,rows,expected=None):
                index=len(list(root.glob('input-*.csv')));h,c,_,_,body=build_utilities.CURATED_WORKFLOWS[name]
                app=root/'app.py';app.write_text(build_utilities.source(h,c,body),encoding='utf8')
                src=root/f'input-{index}.csv';dst=root/f'out-{index}.csv'
                with src.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([h.split(',')]+rows)
                proc=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],capture_output=True,timeout=20)
                if expected is None:
                    self.assertNotEqual(proc.returncode,0);self.assertFalse(dst.exists());return
                self.assertEqual(proc.returncode,0,proc.stderr)
                with dst.open(encoding='utf8',newline='') as f:self.assertEqual(list(csv.reader(f)),[c.split(',')]+[[str(v) for v in x] for x in expected])
            name='LOGISTICS-ELIGIBLE-STOCK-TRANSFER-PLAN'
            run(name,[['supply','P','S','U','A','2026-12-01',6],['need','P','S','U','B','2026-12-02',4],['need','P','S','U','C','2026-12-03',4],['need','P','S','KG','D','2026-12-02',3]],[['P','S','KG','D','2026-12-02','','',0,3,'uncovered_need'],['P','S','U','B','2026-12-02','A','2026-12-01',4,0,'proposed_transfer'],['P','S','U','C','2026-12-03','A','2026-12-01',2,0,'proposed_transfer'],['P','S','U','C','2026-12-03','','',0,2,'uncovered_need']])
            run(name,[['supply','P','S','U','A','2026-12-01',2],['need','P','S','U','A','2026-12-02',1]])
            run(name,[['supply','P','S','U','A','2026-02-29',1]])
            name='LOGISTICS-FORECAST-BIAS-ABSOLUTE-ERROR'
            run(name,[['F','U','1',0,3],['F','U','2',2,1],['F','KG','1',5,0]],[['F','KG',1,5,0,5,5,'','','no_actual_volume'],['F','U',2,2,4,-2,4,-5000,10000,'computed']])
            run(name,[['F','U','1',0,3],['F','U','1',0,3]]);run(name,[['F','U','1',-1,2]])
            name='HOTEL-ARRIVAL-WINDOW-WORKLOAD'
            run(name,[['arrival','H','2026-12-25','D','S','A','08:00','09:00',3,5,0]],[['H','2026-12-25','D','S','08:00','09:00',3,15,'','','capacity_unknown']])
            run(name,[['capacity','H','2026-12-25','D','S','A','08:00','09:00',0,0,45],['capacity','H','2026-12-25','D','T','B','08:30','09:30',0,0,45]])
            run(name,[['capacity','H','2026-12-25','D','S','A','08:00','09:00',0,0,45],['capacity','H','2026-12-25','D','S','B','08:00','09:00',0,0,45]])
            run(name,[['arrival','H','2026-12-25','D','S','A','09:00','08:00',3,5,0]])

    def test_v111_exact_professional_workflows_end_to_end(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definitions=p.PRODUCT_PROFILES[50:53];resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                from titan_discovery import discover,route_contracts,public_specific_occupations,SPECIFIC_NEEDS
                jobs={}
                for job,title,benefit,workflow in SPECIFIC_NEEDS[50:53]:jobs.setdefault(job,[]).append({'title':title,'benefit':benefit})
                source=state/'flux/metiers/systems.json';source.parent.mkdir(parents=True);source.write_text(json.dumps(jobs,ensure_ascii=False),encoding='utf8')
                self.assertEqual(discover(db,state)['new_candidates'],3)
                self.assertEqual(route_contracts(db)['new_contracts'],3)
                self.assertEqual(route_contracts(db)['processed'],0)
                for name,workflow,key,digest in definitions:
                    self.assertIsNone(digest)
                    self.assertIsNotNone(db.execute('SELECT id FROM innovation_needs WHERE id=?',(key.lower(),)).fetchone())
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],3)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],3)
                self.assertEqual(sorted(x[0] for x in public_specific_occupations(db).values()),["G1411","N1209","N1301"])
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),3);self.assertTrue(all(x['built'] for x in batch))
                self.assertTrue(all(p.resolve_profile(state,profile) is None for profile in definitions))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=[p.resolve_profile(state,profile) for profile in definitions];self.assertTrue(all(v is not None for v in resolved))
                # Preserve prior cohort results without re-executing unavailable archives.
                first={name:{'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed'} for name,workflow,key,digest in p.PRODUCT_PROFILES[:50]}
                factory_control.atomic_json(state/'product-qualification.json',{'revision':p.PRODUCT_QUALITY_REVISION,'products':first})
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    for n in range(1,4):
                        p.qualify_one_product(state,factory_control.defaults());proof=p.product_quality_snapshot(state,123,16);self.assertEqual(len(proof['receipts']),n)
                self.assertEqual([(r[0],r[2],r[3],r[5]) for r in proof['receipts']],[('stock_transfers',5000,5000,6),('forecast_bias',5000,1000,6),('hotel_arrivals',5000,1000,6)])
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                # A nonmatching local metadata digest cannot authorize a different archive.
                feed=json.loads((state/'public-catalog.json').read_text());sku='FLUX-PY-INNOV-'+definitions[0][2]
                for row in feed['products']:
                    if row['sku']==sku:row['sha256']='f'*64
                factory_control.atomic_json(state/'public-catalog.json',feed)
                self.assertIsNone(p.resolve_profile(state,definitions[0]));self.assertEqual(len(p.product_quality_snapshot(state,124,16)['receipts']),2)

    def test_delivery_route_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='delivery_exact')
            self.assertEqual(definition[0],'delivery_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the delivery need; the production router retains every researched need.
            delivery=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='DELIVERY-EXACT-TIME-WINDOW-ROUTE')
            self.assertEqual(len(delivery),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',delivery):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,17)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['delivery_exact',resolved[3],1690,130])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,6760,520))
                    self.assertEqual(stress['last'][:4],['delivery_exact',resolved[3],6760,520])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,17))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_cut_plan_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='cut_exact')
            self.assertEqual(definition[0],'cut_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the workshop need; the production router retains every researched need.
            cut=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='WOOD-LINEAR-CUT-PLAN-EXACT')
            self.assertEqual(len(cut),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',cut):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,18)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['cut_exact',resolved[3],85,111])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,340,438))
                    self.assertEqual(stress['last'][:4],['cut_exact',resolved[3],340,438])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,18))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_lot_cost_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='lot_cost_exact')
            self.assertEqual(definition[0],'lot_cost_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the replenishment need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='LOGISTICS-EXACT-LOT-COST-PLAN')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,19)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['lot_cost_exact',resolved[3],3025,3025])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,12100,12100))
                    self.assertEqual(stress['last'][:4],['lot_cost_exact',resolved[3],12100,12100])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,19))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_workshop_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='workshop_exact')
            self.assertEqual(definition[0],'workshop_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the workshop scheduling need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='WORKSHOP-EXACT-WEIGHTED-TARDINESS')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,20)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['workshop_exact',resolved[3],70,75])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,280,300))
                    self.assertEqual(stress['last'][:4],['workshop_exact',resolved[3],280,300])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,20))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_rental_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='rental_exact')
            self.assertEqual(definition[0],'rental_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the rental allocation need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='RENTAL-EXACT-ASSET-ASSIGNMENT')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,21)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['rental_exact',resolved[3],8400,205])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,33600,820))
                    self.assertEqual(stress['last'][:4],['rental_exact',resolved[3],33600,820])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,21))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_payment_subset_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='payment_subset_exact')
            self.assertEqual(definition[0],'payment_subset_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the payment reconciliation need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,22)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['payment_subset_exact',resolved[3],625,115])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,2500,460))
                    self.assertEqual(stress['last'][:4],['payment_subset_exact',resolved[3],2500,460])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,22))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_process_alignment_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='process_alignment_exact')
            self.assertEqual(definition[0],'process_alignment_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the process conformance need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='QUALITY-EXACT-PROCESS-ALIGNMENT')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,23)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['process_alignment_exact',resolved[3],4981,4975])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,19924,19918))
                    self.assertEqual(stress['last'][:4],['process_alignment_exact',resolved[3],19924,19918])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,23))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_print_strip_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='print_strip_exact')
            self.assertEqual(definition[0],'print_strip_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the print layout need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='PRINT-EXACT-STRIP-IMPOSITION')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,24)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['print_strip_exact',resolved[3],1250,1250])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,5000,5000))
                    self.assertEqual(stress['last'][:4],['print_strip_exact',resolved[3],5000,5000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,24))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_support_sla_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='support_sla_exact')
            self.assertEqual(definition[0],'support_sla_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the support SLA need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='SUPPORT-EXACT-BUSINESS-SLA')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,25)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['support_sla_exact',resolved[3],756,250])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,3024,1000))
                    self.assertEqual(stress['last'][:4],['support_sla_exact',resolved[3],3024,1000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,25))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_shift_oee_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='shift_oee_exact')
            self.assertEqual(definition[0],'shift_oee_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the shift OEE need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='MANUFACTURING-EXACT-SHIFT-OEE')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,26)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['shift_oee_exact',resolved[3],5000,1250])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,5000))
                    self.assertEqual(stress['last'][:4],['shift_oee_exact',resolved[3],20000,5000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,26))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_event_room_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='event_room_exact')
            self.assertEqual(definition[0],'event_room_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the event room need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='EVENT-EXACT-ROOM-POOL')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,27)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['event_room_exact',resolved[3],5000,5000])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,20000))
                    self.assertEqual(stress['last'][:4],['event_room_exact',resolved[3],20000,20000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,27))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_supplier_tiers_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='supplier_tiers_exact')
            self.assertEqual(definition[0],'supplier_tiers_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the supplier tiers need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='PROCUREMENT-EXACT-SUPPLIER-TIERS')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,28)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['supplier_tiers_exact',resolved[3],1536,640])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,6144,2560))
                    self.assertEqual(stress['last'][:4],['supplier_tiers_exact',resolved[3],6144,2560])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,28))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_energy_peak_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='energy_peak_exact')
            self.assertEqual(definition[0],'energy_peak_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the energy peak need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='ENERGY-EXACT-ROLLING-PEAK')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,29)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['energy_peak_exact',resolved[3],5000,1250])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,5000))
                    self.assertEqual(stress['last'][:4],['energy_peak_exact',resolved[3],20000,5000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,29))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_pchart_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='pchart_exact')
            self.assertEqual(definition[0],'pchart_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the p-chart need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='QUALITY-EXACT-PCHART-REVIEW')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,30)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['pchart_exact',resolved[3],5000,1000])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,4000))
                    self.assertEqual(stress['last'][:4],['pchart_exact',resolved[3],20000,4000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,30))
                self.assertIsNone(p.product_stress_snapshot(state,125))
    def test_menu_purchase_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='menu_purchase_exact')
            self.assertEqual(definition[0],'menu_purchase_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the menu procurement need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='CATERING-EXACT-MENU-PURCHASE')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,31)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['menu_purchase_exact',resolved[3],5000,1000])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,4000))
                    self.assertEqual(stress['last'][:4],['menu_purchase_exact',resolved[3],20000,4000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,31))
                self.assertIsNone(p.product_stress_snapshot(state,125))
    def test_contact_queue_staff_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='contact_queue_staff')
            self.assertEqual(definition[0],'contact_queue_staff')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the contact queue need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='CONTACT-CENTER-QUEUE-STAFFING')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,32)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['contact_queue_staff',resolved[3],5000,5000])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,20000))
                    self.assertEqual(stress['last'][:4],['contact_queue_staff',resolved[3],20000,20000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,32))
                self.assertIsNone(p.product_stress_snapshot(state,125))
    def test_fleet_energy_exact_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='fleet_energy_exact')
            self.assertEqual(definition[0],'fleet_energy_exact')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the fleet energy need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='FLEET-EXACT-ENERGY-ALLOCATION')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,33)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['fleet_energy_exact',resolved[3],1250,1939])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,5000,7750))
                    self.assertEqual(stress['last'][:4],['fleet_energy_exact',resolved[3],5000,7750])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,33))
                self.assertIsNone(p.product_stress_snapshot(state,125))
    def test_sparse_demand_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='sparse_demand')
            self.assertEqual(definition[0],'sparse_demand')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the sparse demand need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='SUPPLY-INTERMITTENT-DEMAND-BACKTEST')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,34)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['sparse_demand',resolved[3],5000,200])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,800))
                    self.assertEqual(stress['last'][:4],['sparse_demand',resolved[3],20000,800])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,34))
                self.assertIsNone(p.product_stress_snapshot(state,125))
    def test_km_reliability_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='km_reliability')
            self.assertEqual(definition[0],'km_reliability')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the right censored reliability need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,35)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['km_reliability',resolved[3],5000,900])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,3600))
                    self.assertEqual(stress['last'][:4],['km_reliability',resolved[3],20000,3600])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,35))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_label_review_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='label_review')
            self.assertEqual(definition[0],'label_review')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the catalogue label review need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='PROCUREMENT-EXACT-LABEL-REVIEW')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,36)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['label_review',resolved[3],5000,2500])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,10000))
                    self.assertEqual(stress['last'][:4],['label_review',resolved[3],20000,10000])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,36))
                self.assertIsNone(p.product_stress_snapshot(state,125))
    def test_attribute_agreement_archive_qualification_and_stress(self):
        import sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,zlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='attribute_agreement')
            self.assertEqual(definition[0],'attribute_agreement')
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            # This exact archive fixture isolates the paired agreement need; the production router retains every researched need.
            lot=tuple(n for n in titan_discovery.RESEARCHED_NEEDS if n[-1]=='QUALITY-EXACT-ATTRIBUTE-AGREEMENT')
            self.assertEqual(len(lot),1)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(titan_discovery,'RESEARCHED_NEEDS',lot):
                self.assertEqual(titan_discovery.register_researched_needs(db)['new_candidates'],1)
                self.assertEqual(titan_discovery.route_contracts(db)['new_contracts'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)['approved'],1)
                titan_design.seed(db)
                batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'),patch.object(factory_control,'resource_snapshot',return_value=resources):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                with patch.object(factory_control,'resource_snapshot',return_value=resources):
                    p.qualify_one_product(state,factory_control.defaults())
                    proof=p.product_quality_snapshot(state,123,37)
                    self.assertIsNotNone(proof)
                    receipt=proof['receipts'][0];self.assertEqual(receipt[:4],['attribute_agreement',resolved[3],5000,1400])
                    self.assertEqual(receipt[5],6)
                    p.qualify_one_product(state,factory_control.defaults())
                    stress=p.product_stress_snapshot(state,124)
                    self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,5600))
                    self.assertEqual(stress['last'][:4],['attribute_agreement',resolved[3],20000,5600])
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                    self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                # Replaced archive must invalidate both receipts. No public sale.
                feed=json.loads((state/'public-catalog.json').read_text());self.assertEqual(len(feed['products']),1)
                self.assertFalse(feed['products'][0]['payment_enabled'])
                archive=state/'output'/'utilities'/('FLUX-PY-INNOV-'+definition[2]+'.zip');archive.write_bytes(b'changed test archive')
                self.assertIsNone(p.product_quality_snapshot(state,125,37))
                self.assertIsNone(p.product_stress_snapshot(state,125))

    def test_autonomous_histogram_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='histogram');name=p.HISTOGRAM_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'histogram'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            histogram_needs=tuple(x for x in titan_discovery.AUTONOMOUS_RESEARCHED_NEEDS if x[-1]=='histogram')
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')),patch.object(titan_discovery,'AUTONOMOUS_RESEARCHED_NEEDS',histogram_needs):
                self.assertEqual(titan_discovery.register_autonomous_needs(db)['new_candidates'],1)
                with patch('titan_local_design.urllib.request.urlopen',return_value=response(spec)):
                    self.assertEqual(titan_local_design.run(db,limit=1,review_enabled=True)['review_pending'],1)
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.run(db,limit=1,review_enabled=True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,38);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['histogram',resolved[3],5000,600])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,2400))
                self.assertEqual(stress['last'][:4],['histogram',resolved[3],20000,2400]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['histogram']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'histogram')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,600))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,38))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_sequence_gap_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='sequence_gap');name=p.SEQUENCE_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'sequence_gap'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_SEQUENCE_NEED
                need=titan_discovery.PUBLIC_SEQUENCE_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,source_revision))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,39);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['sequence_gap',resolved[3],5000,700])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,2800))
                self.assertEqual(stress['last'][:4],['sequence_gap',resolved[3],20000,2800]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['sequence_gap']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'sequence_gap')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,700))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,39))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_terminology_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='terminology');name=p.TERMINOLOGY_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'terminology'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_TERMINOLOGY_NEED
                need=titan_discovery.PUBLIC_TERMINOLOGY_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("terminology",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,40);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['terminology',resolved[3],5000,4000])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,16000))
                self.assertEqual(stress['last'][:4],['terminology',resolved[3],20000,16000]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['terminology']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'terminology')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,4000))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,40))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_capacity_assignment_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='capacity_assignment');name=p.CAPACITY_ASSIGNMENT_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'capacity_assignment'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_CAPACITY_NEED
                need=titan_discovery.PUBLIC_CAPACITY_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("capacity_assignment",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,41);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['capacity_assignment',resolved[3],5000,3250])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,13000))
                self.assertEqual(stress['last'][:4],['capacity_assignment',resolved[3],20000,13000]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['capacity_assignment']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'capacity_assignment')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,3250))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,41))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_error_budget_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='error_budget');name=p.ERROR_BUDGET_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'error_budget'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_ERROR_BUDGET_NEED
                need=titan_discovery.PUBLIC_ERROR_BUDGET_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("error_budget",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,42);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['error_budget',resolved[3],5000,250])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,1000))
                self.assertEqual(stress['last'][:4],['error_budget',resolved[3],20000,1000]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['error_budget']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'error_budget')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,250))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,42))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_restore_evidence_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='restore_evidence');name=p.RESTORE_EVIDENCE_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'restore_evidence'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_RESTORE_EVIDENCE_NEED
                need=titan_discovery.PUBLIC_RESTORE_EVIDENCE_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("restore_evidence",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,43);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['restore_evidence',resolved[3],5000,250])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,1000))
                self.assertEqual(stress['last'][:4],['restore_evidence',resolved[3],20000,1000]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['restore_evidence']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'restore_evidence')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,250))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,43))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_ticket_classifier_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='ticket_classifier');name=p.TICKET_CLASSIFIER_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'ticket_classifier'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_TICKET_CLASSIFIER_NEED
                need=titan_discovery.PUBLIC_TICKET_CLASSIFIER_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("ticket_classifier",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,44);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['ticket_classifier',resolved[3],5000,4995])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,19995))
                self.assertEqual(stress['last'][:4],['ticket_classifier',resolved[3],20000,19995]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['ticket_classifier']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'ticket_classifier')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,4995))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,44))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_price_grid_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='price_grid');name=p.PRICE_GRID_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'price_grid'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_PRICE_GRID_NEED
                need=titan_discovery.PUBLIC_PRICE_GRID_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("price_grid",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,45);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['price_grid',resolved[3],5000,2500])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,10000))
                self.assertEqual(stress['last'][:4],['price_grid',resolved[3],20000,10000]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['price_grid']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'price_grid')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,2500))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,45))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_complaint_queue_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='complaint_queue');name=p.COMPLAINT_QUEUE_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'complaint_queue'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_COMPLAINT_QUEUE_NEED
                need=titan_discovery.PUBLIC_COMPLAINT_QUEUE_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("complaint_queue",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,46);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['complaint_queue',resolved[3],5000,4999])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,19999))
                self.assertEqual(stress['last'][:4],['complaint_queue',resolved[3],20000,19999]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['complaint_queue']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'complaint_queue')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,4999))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,46))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])


    def test_autonomous_channel_contribution_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='channel_contribution');name=p.CHANNEL_CONTRIBUTION_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'channel_contribution'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_CHANNEL_CONTRIBUTION_NEED
                need=titan_discovery.PUBLIC_CHANNEL_CONTRIBUTION_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("channel_contribution",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,47);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['channel_contribution',resolved[3],5000,12])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,12))
                self.assertEqual(stress['last'][:4],['channel_contribution',resolved[3],20000,12]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['channel_contribution']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'channel_contribution')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,12))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,47))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_rental_rotation_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='rental_rotation');name=p.RENTAL_ROTATION_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'rental_rotation'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_RENTAL_ROTATION_NEED
                need=titan_discovery.PUBLIC_RENTAL_ROTATION_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("rental_rotation",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,48);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['rental_rotation',resolved[3],5000,1000])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,4000))
                self.assertEqual(stress['last'][:4],['rental_rotation',resolved[3],20000,4000]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['rental_rotation']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'rental_rotation')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,1000))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,48))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

    def test_autonomous_recipe_cost_exact_stress_and_private_customer_pack(self):
        import io,os,sqlite3,build_utilities,titan_innovation,titan_design,titan_build,factory,factory_control,titan_discovery,titan_local_design,legacy_titan_qualification as q,zlib
        from contextlib import closing
        from unittest.mock import MagicMock
        def response(value):
            r=MagicMock()
            r.__enter__.return_value.read.return_value=json.dumps({"done":True,"response":json.dumps(value)}).encode()
            return r
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();private=root/'private'/'commerce-staging'
            definition=next(x for x in p.PRODUCT_PROFILES if x[0]=='recipe_cost');name=p.RECIPE_COST_WORKFLOW;sku='FLUX-PY-INNOV-'+definition[2]
            spec={'kind':'recipe_cost'}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB,'cpu_count':4,'load_per_cpu':0.1}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True),patch.object(factory_control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root',return_value=(private,'test')):
                job,title,benefit,kind=titan_discovery.PUBLIC_RECIPE_COST_NEED
                need=titan_discovery.PUBLIC_RECIPE_COST_ID
                source_revision=sorted(titan_discovery.PUBLIC_SEQUENCE_SOURCE_REVISIONS)[0]
                db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)")
                db.execute("INSERT INTO discovery_needs VALUES(?,?,?,?,?)",(need,job,title,benefit,"unverified"))
                titan_local_design.run(db,limit=1,review_enabled=True,should_continue=lambda:False)
                with db:db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',1,0,11)",(need,))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),0)
                with db:db.execute("UPDATE discovery_needs SET source_revision=? WHERE id=?",(source_revision,need))
                self.assertEqual(titan_local_design.recover_exact_review_candidate(db),1)
                self.assertEqual(db.execute("SELECT status FROM ecc_design_reviews").fetchone(),("pending",))
                self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],0)
                self.assertNotIn("recipe_cost",titan_local_design.need_supported_kinds("Document","Donner un titre"))
                with patch('titan_local_design.urllib.request.urlopen',return_value=response({'decision':'accept','reason':'fit'})):
                    self.assertEqual(titan_local_design.review_pending(db,1,'fixture',lambda:True)['accepted'],1)
                self.assertEqual(titan_innovation.evaluate_pending(db,state)['fixture_passed'],1)
                self.assertEqual(titan_innovation.auto_review(db,{},{})['approved'],1)
                titan_design.seed(db);batch=titan_build.run(db,state,factory.inspect,factory.privacy_gate);self.assertEqual(len(batch),1);self.assertTrue(batch[0]['built'])
                self.assertIsNone(p.resolve_profile(state,definition))
                with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(p,'qualify_one_product'):
                    factory.cycle(publish=False)
                resolved=p.resolve_profile(state,definition);self.assertIsNotNone(resolved)
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                proof=p.product_quality_snapshot(state,123,49);self.assertIsNotNone(proof)
                self.assertEqual(proof['receipts'][0][:4],['recipe_cost',resolved[3],5000,1000])
                self.assertNotIn(name,q.profiles_for_state(state))
                p.qualify_one_product(state,factory_control.defaults())
                stress=p.product_stress_snapshot(state,124)
                self.assertEqual((stress['expected'],stress['passed'],stress['rows'],stress['results']),(len(p.PRODUCT_PROFILES),1,20000,4000))
                self.assertEqual(stress['last'][:4],['recipe_cost',resolved[3],20000,4000]);self.assertEqual(stress['last'][5],6)
                self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
                self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
                source=state/'output'/'utilities'/(sku+'.zip');raw=source.read_bytes()
                if os.name!='nt':
                    self.assertNotIn(name,q.profiles_for_state(state))
                    # Test-only Windows evidence simulation, never an actual Windows claim.
                    for path in (state/'product-qualification.json',state/'product-stress.json'):
                        doc=json.loads(path.read_bytes());doc['products']['recipe_cost']['windows']=True;q.control.atomic_json(path,doc)
                profile=q.profiles_for_state(state)[name]
                self.assertEqual(profile['kind'],'recipe_cost')
                self.assertEqual(profile['contract'],spec)
                self.assertEqual((profile['archive_sha256'],profile['input_rows'],profile['output_rows']),(resolved[3],5000,1000))
                candidate=q.prepare(raw,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                pack=q.verify(candidate,name,factory.inspect_members,factory.privacy_gate,spec=spec,profile=profile)
                self.assertEqual(pack['checks'],15)
                self.assertFalse(pack['payment_enabled'])
                with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                    self.assertTrue({'MODELE.csv','RESULTAT-EXEMPLE.csv','GUIDE-FR.txt'}<=set(archive.namelist()))
                if os.name=='nt':
                    with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                        self.assertTrue(q.tick(state,root,q.control.defaults(),factory.inspect_members,factory.privacy_gate))
                        result=q.records(state)[name];self.assertEqual(result['checks'],15)
                        self.assertEqual(q.snapshot(state,result['updated_at'])['passed'],1)
                        self.assertEqual(len(q.private_encryption_candidates(state,private)),1)
                self.assertEqual(source.read_bytes(),raw)
                feed=json.loads((state/'public-catalog.json').read_text())
                self.assertEqual(len(feed['products']),1);self.assertFalse(feed['products'][0]['payment_enabled'])
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(definition[2].lower(),))
                self.assertNotIn(name,q.profiles_for_state(state))
                self.assertIsNone(p.product_quality_snapshot(state,125,49))
                self.assertIsNone(p.product_stress_snapshot(state,125))
                if os.name=='nt':self.assertEqual(q.private_encryption_candidates(state,private),[])

if __name__=="__main__":unittest.main()


class ReceiptLedgerPersistenceTests(unittest.TestCase):
    def test_existing_large_ledgers_remain_readable_and_new_proof_preserves_history(self):
        import factory_control
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();name,workflow,key,_=p.PRODUCT_PROFILES[0];digest='b'*64
            old={f'old{i}':{'sha256':'a'*64,'sku':'FLUX-PY-INNOV-'+'A'*64,'status':'technical_passed','input_rows':5000,'expected_rows':1000,'runtime_ms':100,'checks':6,'windows':True,'payment_enabled':False,'updated_at':1} for i in range(250)}
            basic=state/'product-qualification.json';stress=state/'product-stress.json';legacy=state/'legacy-titan-qualification.json'
            for path,revision in ((basic,p.PRODUCT_QUALITY_REVISION),(stress,p.STRESS_REVISION),(legacy,1)):
                factory_control.atomic_json(path,{'revision':revision,'products':old})
                self.assertGreater(path.stat().st_size,65536)
                self.assertEqual(p.receipt_ledger(path,revision)['products'],old)
            result={'profile':name,'sha256':digest,'sku':'FLUX-PY-INNOV-'+key,'status':'technical_passed','windows':True,'payment_enabled':False,'checks':6,'updated_at':2}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB}
            with patch.object(p,'PRODUCT_PROFILES',p.PRODUCT_PROFILES[:1]),patch.object(p,'resolve_profile',return_value=(name,workflow,key,digest)),patch.object(p,'verify_exact_product',return_value=result),patch.object(factory_control,'resource_snapshot',return_value=resources):
                p.qualify_one_product(state,factory_control.defaults())
                p.qualify_one_product(state,factory_control.defaults())
            for path,revision in ((basic,p.PRODUCT_QUALITY_REVISION),(stress,p.STRESS_REVISION)):
                self.assertEqual(p.receipt_ledger(path,revision)['products'],{**old,name:result})
            import legacy_titan_qualification as q
            self.assertEqual(q.records(state),old)
            self.assertTrue(p.write_receipt_ledger(legacy,1,{**old,name:result}))
            self.assertEqual(q.records(state),{**old,name:result})

    def test_existing_invalid_ledger_never_reinitialized_or_overwritten(self):
        import factory_control
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();basic=state/'product-qualification.json';stress=state/'product-stress.json';legacy=state/'legacy-titan-qualification.json'
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB}
            payloads=[b'{truncated',b'{"revision":99,"products":{}}',b'{"revision":1,"products":{},"products":{}}',b'{"revision":1,"products":[]}',b' '*4097]
            for raw in payloads:
                with self.subTest(raw_len=len(raw)):
                    for path in (basic,stress,legacy):path.write_bytes(raw)
                    with patch.object(p,'MAX_RECEIPT_LEDGER_BYTES',4096),patch.object(p,'resolve_profile') as resolve,patch.object(factory_control,'resource_snapshot',return_value=resources):
                        p.qualify_one_product(state,factory_control.defaults());p.qualify_stress(state,{})
                        resolve.assert_not_called()
                        for path in (basic,stress,legacy):
                            self.assertIsNone(p.receipt_ledger(path,1,allow_missing=True))
                            self.assertFalse(p.write_receipt_ledger(path,1,{}))
                            self.assertEqual(path.read_bytes(),raw)
            fresh=state/'new.json';self.assertIsNone(p.receipt_ledger(fresh,1));self.assertEqual(p.receipt_ledger(fresh,1,allow_missing=True),{'revision':1,'products':{}})
            self.assertTrue(p.write_receipt_ledger(fresh,1,{'first':{'a':1}}))
            previous=fresh.read_bytes()
            with patch.object(p,'MAX_RECEIPT_LEDGER_BYTES',100):
                self.assertFalse(p.write_receipt_ledger(fresh,1,{'first':{'a':1},'second':'x'*200}))
            self.assertEqual(fresh.read_bytes(),previous)
            self.assertIsNone(p.receipt_ledger(fresh,2,allow_missing=True))

    def test_bad_legacy_ledger_blocks_packaging_before_accessing_archives(self):
        import legacy_titan_qualification as q
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();state=root/'data';state.mkdir();path=state/'legacy-titan-qualification.json'
            path.write_bytes(b'{"revision":1,"products":')
            resources={'available_memory_bytes':4*q.control.GIB,'disk_free_bytes':10*q.control.GIB}
            with patch.object(q,'os',SimpleNamespace(name='nt',environ={})),patch.object(q.control,'resource_snapshot',return_value=resources),patch.object(q.control,'private_staging_root') as staging:
                self.assertFalse(q.tick(state,root,q.control.defaults(),None,None))
                staging.assert_not_called()
            self.assertEqual(path.read_bytes(),b'{"revision":1,"products":')

    def test_dangling_and_live_symlinks_are_not_empty_ledgers(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();target=root/'target.json';link=root/'link.json'
            try:link.symlink_to(target)
            except (OSError,NotImplementedError):self.skipTest('symlink privilege unavailable')
            self.assertIsNone(p.receipt_ledger(link,1,allow_missing=True))
            self.assertFalse(p.write_receipt_ledger(link,1,{}));self.assertFalse(target.exists())
            target.write_bytes(b'{"revision":1,"products":{}}')
            self.assertIsNone(p.receipt_ledger(link,1,allow_missing=True))
            self.assertFalse(p.write_receipt_ledger(link,1,{'unexpected':{}}))
            self.assertEqual(target.read_bytes(),b'{"revision":1,"products":{}}')

    def test_receipt_shape_and_nonfinite_values_are_refused_without_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()/'state.json'
            for raw in (b'{"revision":1,"products":{"bad":42}}',
                        b'{"revision":1,"products":{"":{}}}',
                        b'{"revision":1,"products":{"bad":{"runtime_ms":NaN}}}',
                        b'{"revision":1,"products":{"bad":{"runtime_ms":Infinity}}}'):
                path.write_bytes(raw)
                self.assertIsNone(p.receipt_ledger(path,1,allow_missing=True))
                self.assertFalse(p.write_receipt_ledger(path,1,{'valid':{}}))
                self.assertEqual(path.read_bytes(),raw)

    def test_receipt_writer_refuses_partial_history_or_malformed_new_records(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()/'state.json'
            initial={'a':{'status':'technical_passed'},'b':{'status':'technical_failed'}}
            self.assertTrue(p.write_receipt_ledger(path,1,initial))
            before=path.read_bytes()
            for records in ({'a':{}},{'a':{},'b':None},{'a':{},'b':{},'':{}},
                            {'a':{},'b':{},3:{}},{'a':{},'b':{'runtime_ms':float('nan')}}):
                self.assertFalse(p.write_receipt_ledger(path,1,records))
                self.assertEqual(path.read_bytes(),before)
            expected={**initial,'c':{'status':'technical_passed'}}
            self.assertTrue(p.write_receipt_ledger(path,1,expected))
            self.assertEqual(p.receipt_ledger(path,1)['products'],expected)

class QualificationCatalogueIndexTests(unittest.TestCase):
    def test_large_catalogue_resolves_exact_profile_and_index_is_reused(self):
        import sqlite3,build_utilities,titan_queue
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();path=state/'public-catalog.json'
            definition=next(x for x in p.PRODUCT_PROFILES if x[3] is None)
            name,workflow,key,_=definition;sku='FLUX-PY-INNOV-'+key;digest='a'*64
            exact_row={'sku':sku,'sha256':digest,'status':'fixture_tested','family':'Python','payment_enabled':False}
            products=[{'sku':f'FLUX-PY-OTHER-{i:06d}','title':'Test synthetic description '*4,'family':'Python','sha256':'b'*64,'status':'fixture_tested','payment_enabled':False} for i in range(12000)]+[exact_row]
            path.write_text(json.dumps({'schema':1,'products':products}),encoding='utf8')
            self.assertGreater(path.stat().st_size,2_000_000)
            self.assertEqual(p.read(path,2_000_000),{})
            h,o,f,e,body=build_utilities.CURATED_WORKFLOWS[workflow]
            import hashlib
            spec={'generator':'utility','generator_version':hashlib.sha256(build_utilities.source(h,o,body).encode('utf8')).hexdigest()}
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:
                titan_queue.init(db)
                db.execute("INSERT INTO titan_tasks(id,spec,state,artifact_sha256) VALUES(?,?,'built',?)",('t',json.dumps(spec),digest));db.commit()
                with patch.object(p,'_qualification_catalog_cache',None),patch.object(p.json,'loads',wraps=p.json.loads) as parse:
                    self.assertEqual(p.qualification_catalog_row(state,sku),exact_row)
                    for _ in range(69):self.assertEqual(p.qualification_catalog_row(state,sku),exact_row)
                    self.assertEqual(parse.call_count,1)
                    self.assertEqual(len(p._qualification_catalog_cache[1]),1)
                    self.assertEqual(p.resolve_profile(state,definition),(name,workflow,key,digest))
                    db.execute("UPDATE titan_tasks SET spec=? WHERE id='t'",(json.dumps({'generator':'utility','generator_version':'wrong'}),));db.commit()
                    self.assertIsNone(p.resolve_profile(state,definition))
                    db.execute("UPDATE titan_tasks SET spec=? WHERE id='t'",(json.dumps(spec),));db.commit()
                    db.execute("INSERT INTO titan_tasks(id,spec,state,artifact_sha256) VALUES(?,?,'built',?)",('duplicate',json.dumps(spec),digest));db.commit()
                    self.assertIsNone(p.resolve_profile(state,definition))

    def test_cache_invalidates_for_replacement_duplicate_invalid_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();path=state/'public-catalog.json';sku='FLUX-PY-INNOV-'+p.PRODUCT_PROFILES[-1][2]
            row={'sku':sku,'sha256':'a'*64,'status':'fixture_tested','family':'Python','payment_enabled':False}
            def replace(rows):
                temp=state/'new.json';temp.write_text(json.dumps({'schema':1,'products':rows}),encoding='utf8');temp.replace(path)
            with patch.object(p,'_qualification_catalog_cache',None):
                replace([row]);self.assertEqual(p.qualification_catalog_row(state,sku),row)
                newer={**row,'sha256':'b'*64};replace([newer]);self.assertEqual(p.qualification_catalog_row(state,sku),newer)
                replace([row,newer]);self.assertIsNone(p.qualification_catalog_row(state,sku))
                path.write_bytes(b'{"products":[{"sku":"x","sku":"y"}]}');self.assertIsNone(p.qualification_catalog_row(state,sku))
                path.write_bytes(b'{truncated');self.assertIsNone(p.qualification_catalog_row(state,sku))
                replace([row]);self.assertEqual(p.qualification_catalog_row(state,sku),row)
                with patch.object(p,'MAX_QUALIFICATION_CATALOG_BYTES',8):self.assertIsNone(p.qualification_catalog_row(state,sku))
                path.unlink();self.assertIsNone(p.qualification_catalog_row(state,sku))
                target=state/'target.json';target.write_text(json.dumps({'products':[row]}))
                try:path.symlink_to(target)
                except (OSError,NotImplementedError):return
                self.assertIsNone(p.qualification_catalog_row(state,sku))

class QualificationRetryRecoveryTests(unittest.TestCase):
    def test_baseline_and_stress_retry_only_for_exact_recent_failure(self):
        import factory_control
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();name,workflow,key,digest=p.PRODUCT_PROFILES[0];profile=(name,workflow,key,digest)
            basic=state/'product-qualification.json';stress=state/'product-stress.json';now=10000
            valid={'profile':name,'sku':'FLUX-PY-INNOV-'+key,'sha256':digest,'status':'technical_failed','updated_at':now-10,'payment_enabled':False}
            prior={'other':{'status':'technical_passed','sha256':'a'*64}}
            passed={**valid,'status':'technical_passed','updated_at':now,'windows':True,'checks':6,'input_rows':5000,'expected_rows':5000,'runtime_ms':100}
            resources={'available_memory_bytes':4*factory_control.GIB,'disk_free_bytes':10*factory_control.GIB}
            cases=[(valid,False),({**valid,'updated_at':'broken'},True),({**valid,'updated_at':None},True),({**valid,'updated_at':True},True),({**valid,'updated_at':now+100},True),({**valid,'updated_at':now-3600},True),({**valid,'sha256':'f'*64},True),({**valid,'sku':'wrong'},True),({**valid,'profile':'wrong'},True),({**valid,'status':'unknown'},True),({**passed,'sku':'wrong'},True)]
            with patch.object(p,'PRODUCT_PROFILES',(profile,)),patch.object(p.time,'time',return_value=now),patch.object(factory_control,'resource_snapshot',return_value=resources):
                for record,retry in cases:
                    with self.subTest(record=record,retry=retry):
                        factory_control.atomic_json(basic,{'revision':1,'products':{**prior,name:record}})
                        factory_control.atomic_json(stress,{'revision':1,'products':{**prior,name:record}})
                        with patch.object(p,'verify_exact_product',return_value=passed) as verify:
                            p.qualify_one_product(state,factory_control.defaults())
                            self.assertEqual(verify.call_count,int(retry))
                            self.assertEqual(p.receipt_ledger(basic,1)['products'],{**prior,name:passed if retry else record})
                        with patch.object(p,'verify_exact_product',return_value=passed) as verify:
                            p.qualify_stress(state,{name:passed})
                            self.assertEqual(verify.call_count,int(retry))
                            self.assertEqual(p.receipt_ledger(stress,1)['products'],{**prior,name:passed if retry else record})
                        with patch.object(p,'verify_exact_product',return_value=passed) as verify:
                            p.qualify_stress(state,{name:{**passed,'sku':'wrong'}})
                            verify.assert_not_called()
