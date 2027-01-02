import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import catalog_partition as cp
import factory

def p(i,**kw):
    return {"sku":"FLUX-REAL-"+str(i),"title":"Contrôle "+str(i),"brand":"LEVIF FLUX","family":"Python","status":"fixture_tested","payment_enabled":False,"sha256":cp.digest(str(i).encode()),"occupation_codes":["D1438"],**kw}
def export(rows):return {"schema":1,"products":rows}

class Remote:
    def __init__(self,rows):
        self.files={cp.LEGACY:cp.encode(export(rows))};self.commits=0;self.reads=[];self.fail=False
    def head(self):return str(self.commits)
    def read(self,path,ref,optional=False):
        self.reads.append((path,ref))
        if path not in self.files and optional:return None
        return self.files[path]
    def commit(self,head,files):
        if self.fail:raise RuntimeError("concurrent update")
        assert head==self.head()
        self.commits+=1;self.files.update(files)
    def rows(self):
        manifest=cp.read_manifest(self.files[cp.MANIFEST])
        rows=[]
        for prefix,entry in manifest["shards"].items():rows.extend(cp.read_leaf(prefix,entry,self.files[cp.ROOT+entry["file"]],set(manifest["split"])))
        assert len(rows)==len({x["sku"] for x in rows})==manifest["count"]
        return rows

class PartitionTests(unittest.TestCase):
    def test_migrate_actual_metadata_preserving_all_legacy_rows(self):
        current=json.loads((factory.ROOT/"flux/marketplace/public-catalog.json").read_text(encoding="utf8"))["products"]
        remote=Remote(current);prior=remote.files[cp.LEGACY]
        r=cp.publish_partitioned(remote,export(current),factory.merge_public_feed)
        self.assertEqual(r["remote_count"],len(current));self.assertEqual(r["added_metadata"],0)
        self.assertEqual(json.loads(remote.files[cp.LEGACY])["products"],[cp.public_product(x) for x in current])
        from profession_next_workflows import exact_metadata,enrich
        metadata=exact_metadata();actual={x["sku"]:x for x in remote.rows()}
        self.assertEqual(actual,{x["sku"]:cp.public_product(enrich(x,metadata)) for x in current})
        for row in current:
            self.assertEqual({k:v for k,v in actual[row['sku']].items() if k not in ('title','description')},{k:v for k,v in cp.public_product(row).items() if k not in ('title','description')})
    def test_standalone_exact_description_survives_partition_and_rejects_spoofing(self):
        import format_registry
        remote=Remote([])
        rows=[]
        for i,module in enumerate(format_registry.MODULES.values()):
            family="Application" if module.GENERATOR=="standalone_app" else "Web"
            rows.append(p(i,sku=module.SKU,title=module.TITLE,description=module.DESCRIPTION,family=family,status="technical_candidate"))
        cp.publish_partitioned(remote,export(rows),factory.merge_public_feed)
        self.assertEqual({r["sku"]:r for r in remote.rows()},{r["sku"]:r for r in rows})
        for row in rows:
            for changes in ({"description":"unauthorized copy"},{"title":"fake"},{"family":"Python"},{"status":"fixture_tested"},{"payment_enabled":True},{"sku":"FLUX-APP-INNOV-UNKNOWN"},{"qualified_revision":{"fake":True}}):
                prior=remote.commits
                with self.assertRaises(cp.PartitionError):
                    cp.publish_partitioned(remote,export([{**row,**changes}]),factory.merge_public_feed)
                self.assertEqual(remote.commits,prior)
        conflict={**rows[0],"sha256":"a"*64}
        result=cp.publish_partitioned(remote,export([conflict]),factory.merge_public_feed)
        self.assertIn(rows[0]["sku"],result["version_conflicts"])
        self.assertEqual({r["sku"]:r for r in remote.rows()},{r["sku"]:r for r in rows})
    def test_split_append_restart_and_immutable_conflicts(self):
        rows=[p(i) for i in range(500)];remote=Remote(rows[:100]);prior=remote.files[cp.LEGACY]
        with tempfile.TemporaryDirectory() as d:
            ck=Path(d)/"cache.json"
            first=cp.publish_partitioned(remote,export(rows),factory.merge_public_feed,ck,limit=2500)
            self.assertEqual(first["remote_count"],500);self.assertEqual(first["added_metadata"],400)
            self.assertEqual(remote.files[cp.LEGACY],prior);self.assertTrue(cp.read_manifest(remote.files[cp.MANIFEST])["split"])
            # Resume the same input until the bounded checkpoint covers its partitions.
            for _ in range(12):cp.publish_partitioned(remote,export(rows),factory.merge_public_feed,ck,limit=2500)
            self.assertEqual(remote.commits,1);before=len(remote.reads)
            cp.publish_partitioned(remote,export(rows),factory.merge_public_feed,ck,limit=2500)
            self.assertLessEqual(len(remote.reads)-before,2)
            remote.fail=True
            with self.assertRaises(RuntimeError):cp.publish_partitioned(remote,export(rows+[p(500)]),factory.merge_public_feed,ck,limit=2500)
            remote.fail=False
            r=cp.publish_partitioned(remote,export(rows+[p(500)]),factory.merge_public_feed,ck,limit=2500)
            self.assertEqual(r["added_metadata"],1)
            r=cp.publish_partitioned(remote,export(rows+[p(500,sha256="b"*64)]),factory.merge_public_feed,ck,limit=2500)
            self.assertIn("FLUX-REAL-500",r["version_conflicts"])
            self.assertEqual(len(remote.rows()),501);self.assertEqual(next(x for x in remote.rows() if x["sku"]=="FLUX-REAL-500")["sha256"],p(500)["sha256"])
    def test_incremental_reconcile_legacy_and_refuse_corruption_without_write(self):
        remote=Remote([p(1)])
        cp.publish_partitioned(remote,export([p(1),p(2)]),factory.merge_public_feed)
        remote.files[cp.LEGACY]=cp.encode(export([p(1),p(3)]))
        cp.publish_partitioned(remote,export([p(2)]),factory.merge_public_feed)
        self.assertEqual(len(remote.rows()),3)
        manifest=cp.read_manifest(remote.files[cp.MANIFEST])
        prefix=cp.route(p(2)["sku"],set(manifest["split"]));path=cp.ROOT+manifest["shards"][prefix]["file"]
        remote.files[path]=b"corrupt"
        prior=remote.commits
        with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([p(2)]),factory.merge_public_feed)
        self.assertEqual(remote.commits,prior)
    def test_reject_unsafe_new_metadata(self):
        remote=Remote([])
        for entry in [p(1,payment_enabled=True),p(1,private_path="secret"),p(1,sha256="not-a-sha"),p(1,occupation_codes=["PRIVATE"])]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([entry]),factory.merge_public_feed)
        self.assertEqual(remote.commits,0)
    def test_qualified_metadata_stays_private_and_validation_remains(self):
        from heritage_publication import PROFILES
        from heritage_recovery import registry
        from legacy_titan_qualification import PROFILES as legacy
        ident,(sku,title,n,rows,alerts,group)=next(iter(PROFILES.items()))
        orig=registry(Path(cp.__file__).with_name("heritage-register.json"))[ident]
        proof={"kind":"independent_windows_fixture","checks":6,"input_rows":n,"output_rows":rows,"alert_rows":alerts,"runtime_ms":100,"original_sha256":orig,"historical_revision":"rev2" if group=="deep" else "baseline1"}
        historical=p(1,sku=sku,title=title,technical_evidence=proof)
        name,profile=next(iter(legacy.items()))
        revision={"kind":"independent_windows_upgrade","version":"legacy-safe2","availability":"private_candidate","original_sha256":profile["archive_sha256"],"candidate_sha256":"a"*64,"input_rows":profile["input_rows"],"output_rows":profile["output_rows"],"checks":10+(name=="INVOICE-INSTALLMENT-SCHEDULE"),"runtime_ms":42}
        upgraded=p(2,sku=profile["sku"],sha256=profile["archive_sha256"],qualified_revision=revision)
        remote=Remote([])
        cp.publish_partitioned(remote,export([historical,upgraded]),factory.merge_public_feed)
        from profession_next_workflows import exact_metadata,enrich
        self.assertEqual({x["sku"]:x for x in remote.rows()},{x["sku"]:cp.public_product(enrich(x,exact_metadata())) for x in (historical,upgraded)})
        prior=remote.commits
        for bad in [{**historical,"technical_evidence":{**proof,"private_path":"secret"}},
                    {**historical,"technical_evidence":{**proof,"original_sha256":"a"*64}},
                    {**historical,"technical_evidence":{**proof,"input_rows":n+1}},
                    {**upgraded,"qualified_revision":{**revision,"availability":"public"}},
                    {**upgraded,"qualified_revision":{**revision,"candidate_sha256":profile["archive_sha256"]}}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.commits,prior)
    def test_current_historical_revision_and_customer_copy_remain_private(self):
        import heritage_publication as pub
        from heritage_recovery import registry
        rows=[]
        for ident,(sku,title,n,out,alerts,group) in pub.PROFILES.items():
            if sku not in pub.DESCRIPTIONS:continue
            original=registry(Path(cp.__file__).with_name('heritage-register.json'))[ident]
            proof={'kind':'independent_windows_fixture','checks':6,'input_rows':n,'output_rows':out,'alert_rows':alerts,'runtime_ms':150,'original_sha256':original,'historical_revision':pub.expected_revision(ident,group)}
            rows.append({'sku':sku,'title':title,'brand':'LEVIF FLUX','family':'Python','status':'fixture_tested','payment_enabled':False,'sha256':cp.digest(sku.encode()),'description':pub.DESCRIPTIONS[sku],'technical_evidence':proof})
        self.assertEqual(len(rows),6);remote=Remote([]);cp.publish_partitioned(remote,export(rows),factory.merge_public_feed);self.assertEqual({r['sku']:r for r in remote.rows()},{r['sku']:cp.public_product(r) for r in rows})
        self.assertTrue(all('technical_evidence' not in r and 'qualified_revision' not in r for r in remote.rows()))
        rule=next(r for r in rows if r['sku']=='FLUX-REGLES-OPTIONS-V1');prior=remote.commits
        for bad in [{**rule,'technical_evidence':{**rule['technical_evidence'],'historical_revision':'baseline1'}},{**rule,'description':'Texte non validé'},{k:v for k,v in rule.items() if k!='technical_evidence'}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(prior,remote.commits)
    def test_proofless_exact_legacy_replay_never_admits_changed_metadata(self):
        import heritage_publication as pub
        sku='FLUX-KITS-V1'
        title=next(v[1] for v in pub.PROFILES.values() if v[0]==sku)
        existing=p(1,sku=sku,title=title,description=pub.DESCRIPTIONS[sku])
        remote=Remote([existing])
        cp.publish_partitioned(remote,export([existing]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[existing])
        prior=remote.commits
        cp.publish_partitioned(remote,export([existing]),factory.merge_public_feed)
        self.assertEqual(remote.commits,prior)
        for changed in [{**existing,"sha256":"b"*64},{**existing,"occupation_codes":["D1439"]},
                        {**existing,"title":"Changed title"},{**existing,"technical_evidence":{}}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([changed]),factory.merge_public_feed)
        self.assertEqual(remote.commits,prior)
        empty=Remote([])
        with self.assertRaises(cp.PartitionError):cp.publish_partitioned(empty,export([existing]),factory.merge_public_feed)
        self.assertEqual(empty.commits,0)

    def test_restored_metier_json_copy_and_private_proof_gate(self):
        import metier_deep as md
        proofs=[[name,md.PROFILES[name]['sha'],cp.digest(name.encode()),*md.SPECS[name],300,6] for name in md.JSON_REPORTS]
        with patch.object(md,'verified',return_value=proofs):
            rows=md.public_metadata(Path('.'),Path('.'))
        remote=Remote([]);cp.publish_partitioned(remote,export(rows),factory.merge_public_feed)
        self.assertEqual(len(remote.rows()),12)
        self.assertTrue(all('technical_evidence' not in row and 'description' in row for row in remote.rows()))
        prior=remote.commits
        for row in rows:
            for bad in [{**row,'description':'rapport privé'}, {**row,'occupation_codes':['D1234']},
                        {k:v for k,v in row.items() if k!='technical_evidence'}]:
                with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.commits,prior)

    def test_remove_existing_proofs_without_changing_commercial_fields(self):
        old=p(1,price_cents=3900,stripe_price_id="price_existing",payment_enabled=True,
              technical_evidence={"runtime_ms":42},qualified_revision={"checks":6})
        new=p(2,technical_evidence={"runtime_ms":17})
        # The local receipt objects themselves are immutable.
        merged,_=factory.merge_public_feed(export([old]),export([new]))
        self.assertEqual(merged['products'],[cp.public_product(old),cp.public_product(new)])
        self.assertIn('technical_evidence',old);self.assertIn('qualified_revision',old)
        remote=Remote([old]);cp.publish_partitioned(remote,export([p(2)]),factory.merge_public_feed)
        self.assertEqual(json.loads(remote.files[cp.LEGACY])['products'],[cp.public_product(old)])
        self.assertEqual({x['sku']:x for x in remote.rows()},{x['sku']:x for x in [cp.public_product(old),p(2)]})
        # Simulate an older partition-only row with a stale health receipt, and
        # verify that a later (empty) local export cannot leave it accessible.
        manifest=cp.read_manifest(remote.files[cp.MANIFEST]);split=set(manifest['split'])
        prefix=cp.route(old['sku'],split);entry=manifest['shards'][prefix]
        dirty_rows=cp.read_leaf(prefix,entry,remote.files[cp.ROOT+entry['file']],split)
        dirty_rows=[{**x,'technical_evidence':{'runtime_ms':3}} if x['sku']==old['sku'] else x for x in dirty_rows]
        entry,body=cp.leaf_data(prefix,dirty_rows,cp.LEAF);manifest['shards'][prefix]=entry
        remote.files[cp.MANIFEST]=cp.encode(manifest);remote.files[cp.ROOT+entry['file']]=body;remote.files[cp.LEGACY]=cp.encode(export([]))
        cp.publish_partitioned(remote,export([]),factory.merge_public_feed)
        self.assertEqual({x['sku']:x for x in remote.rows()},{x['sku']:x for x in [cp.public_product(old),p(2)]})

    def test_exact_profession_customer_copy_preserves_commercial_identity(self):
        from profession_next_workflows import exact_metadata,enrich,LEGACY_CUSTOMER_COPY
        metadata=exact_metadata()
        from build_utilities import PROFESSION_WORKFLOW_GUIDES
        from titan_innovation import exact_compiler_metadata
        self.assertEqual(len(metadata),len(PROFESSION_WORKFLOW_GUIDES)+len(LEGACY_CUSTOMER_COPY)+11+len(exact_compiler_metadata()))
        sku='FLUX-PY-INNOV-34FDCAA5AA2A849E655DD2CA8501DF7F233DB8066AC7F506A28F4045FA2C81E9'
        self.assertIn(sku,metadata)
        row={'sku':sku,'title':'Logistics fefo lot allocation','brand':'LEVIF FLUX','family':'Python','status':'fixture_tested','payment_enabled':False,'sha256':'a'*64,'price_cents':3900,'occupation_codes':['N1209'],'technical_evidence':{'runtime_ms':15}}
        title,desc,_=metadata[sku]
        old=row.copy();current=row.copy();value,_=factory.merge_public_feed(export([old]),export([current]));new=value['products'][0]
        self.assertEqual(new['title'],title);self.assertEqual(new['description'],desc)
        self.assertEqual(new['price_cents'],3900);self.assertEqual(new['occupation_codes'],['N1209']);self.assertFalse(new['payment_enabled']);self.assertNotIn('technical_evidence',new)
        self.assertNotIn('description',old);self.assertIn('technical_evidence',current)
        self.assertEqual(factory.merge_public_feed(value,export([current]))[0],value)
        manual={**row,'title':'Titre commercial validé','description':'Texte approuvé.'}
        self.assertEqual(factory.merge_public_feed(export([manual]),export([current]))[0]['products'][0],cp.public_product(manual))
        commercial={**row,'payment_enabled':True,'stripe_price_id':'price_test'}
        self.assertEqual(factory.merge_public_feed(export([commercial]),export([current]))[0]['products'][0],cp.public_product(commercial))
        changed={**row,'sha256':'b'*64}
        self.assertEqual(factory.merge_public_feed(export([row]),export([changed]))[0]['products'][0],cp.public_product(row))
        incoming=enrich({k:v for k,v in current.items() if k not in ('technical_evidence','price_cents')},metadata)
        remote=Remote([row]);cp.publish_partitioned(remote,export([incoming]),factory.merge_public_feed)
        self.assertEqual(remote.rows()[0]['description'],desc)
        with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([{**incoming,'description':'Texte non approuvé.'}]),factory.merge_public_feed)

    def test_legacy_descriptions_require_original_archive_digest_and_preserve_identity(self):
        from profession_next_workflows import exact_metadata,enrich,LEGACY_CUSTOMER_COPY
        import legacy_titan_qualification as legacy
        from build_utilities import PROFESSION_WORKFLOW_GUIDES
        import hashlib,json
        metadata=exact_metadata()
        curated={'FLUX-PY-INNOV-'+hashlib.sha256(json.dumps({'kind':'curated','workflow':name},sort_keys=True,separators=(',',':')).encode()).hexdigest().upper() for name in PROFESSION_WORKFLOW_GUIDES}
        historical={legacy.PROFILES[name]['sku'] for name in LEGACY_CUSTOMER_COPY}
        sequence={"FLUX-PY-INNOV-"+hashlib.sha256(json.dumps({"kind":"sequence_gap"},sort_keys=True,separators=(",",":")).encode()).hexdigest().upper()}
        from titan_innovation import exact_compiler_metadata
        self.assertEqual(set(metadata),curated|historical|sequence|set(exact_compiler_metadata())|{"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"terminology"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"capacity_assignment"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"error_budget"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"restore_evidence"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"ticket_classifier"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"price_grid"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"complaint_queue"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"channel_contribution"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"rental_rotation"}').hexdigest().upper(),"FLUX-PY-INNOV-"+hashlib.sha256(b'{"kind":"recipe_cost"}').hexdigest().upper()})
        self.assertEqual(len(historical),28)
        for name in LEGACY_CUSTOMER_COPY:
            profile=legacy.PROFILES[name];sku=profile['sku'];title,desc,default,digest=metadata[sku]
            self.assertEqual(digest,profile['archive_sha256'])
            row={'sku':sku,'title':default,'brand':'LEVIF FLUX','family':'Python','status':'fixture_tested','payment_enabled':False,'sha256':digest,'price_cents':3900}
            enriched=enrich(row,metadata);self.assertEqual(enriched,{**row,'title':title,'description':desc})
            self.assertEqual(enrich({**row,'sha256':'b'*64},metadata),{**row,'sha256':'b'*64})
            self.assertEqual(enrich({**row,'payment_enabled':True},metadata),{**row,'payment_enabled':True})
            self.assertEqual(enrich({**row,'family':'Application'},metadata),{**row,'family':'Application'})
            manual={**row,'title':'Titre manuel','description':'Description validée.'};self.assertEqual(enrich(manual,metadata),manual)
            result,_=factory.merge_public_feed(export([row]),export([row]));self.assertEqual(result['products'],[enriched])
            self.assertEqual(factory.merge_public_feed(result,export([row]))[0],result)
        profile=legacy.PROFILES['PROJECT-DEPENDENCY-SCHEDULE'];sku=profile['sku'];title,desc,default,digest=metadata[sku]
        row={'sku':sku,'title':default,'brand':'LEVIF FLUX','family':'Python','status':'fixture_tested','payment_enabled':False,'sha256':digest}
        enriched=enrich(row,metadata);remote=Remote([row]);cp.publish_partitioned(remote,export([enriched]),factory.merge_public_feed)
        self.assertEqual(remote.rows()[0]['description'],desc)
        with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([{**enriched,'sha256':'b'*64}]),factory.merge_public_feed)

    def test_canonical_compiler_metadata_partition_replay_and_spoof_refusal(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_innovation import exact_compiler_metadata
        import titan_typed_ratio as r,titan_local_design as design
        sku='FLUX-PY-INNOV-'+cp.digest(design.canonical_candidate({'kind':r.KIND,'program':r.synthesize()}).encode()).upper()
        metadata=exact_metadata();self.assertEqual(exact_compiler_metadata()[sku],(r.TITLE,r.DESCRIPTION,r.TITLE))
        row=p(1,sku=sku,title=r.TITLE,occupation_codes=['D1414','D1502','I1325'])
        expected={**row,'description':r.DESCRIPTION};self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([expected]);cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed);self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,'description':'Unverified claim'},{**expected,'sku':'FLUX-PY-INNOV-'+'A'*64},{**expected,'status':'technical_candidate'},{**expected,'payment_enabled':True}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_sequence_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import SEQUENCE_TITLE,SEQUENCE_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"sequence_gap"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=SEQUENCE_TITLE,occupation_codes=["H1228","I1633"])
        expected={**row,"description":SEQUENCE_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_terminology_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import TERMINOLOGY_TITLE,TERMINOLOGY_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"terminology"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=TERMINOLOGY_TITLE,occupation_codes=["E1120"])
        expected={**row,"description":TERMINOLOGY_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_capacity_assignment_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import CAPACITY_ASSIGNMENT_TITLE,CAPACITY_ASSIGNMENT_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"capacity_assignment"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=CAPACITY_ASSIGNMENT_TITLE,occupation_codes=["E1120"])
        expected={**row,"description":CAPACITY_ASSIGNMENT_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_error_budget_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import ERROR_BUDGET_TITLE,ERROR_BUDGET_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"error_budget"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=ERROR_BUDGET_TITLE,occupation_codes=["M1826"])
        expected={**row,"description":ERROR_BUDGET_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_restore_evidence_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import RESTORE_EVIDENCE_TITLE,RESTORE_EVIDENCE_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"restore_evidence"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=RESTORE_EVIDENCE_TITLE,occupation_codes=["M1826"])
        expected={**row,"description":RESTORE_EVIDENCE_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_ticket_classifier_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import TICKET_CLASSIFIER_TITLE,TICKET_CLASSIFIER_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"ticket_classifier"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=TICKET_CLASSIFIER_TITLE,occupation_codes=["I1206"])
        expected={**row,"description":TICKET_CLASSIFIER_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_price_grid_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import PRICE_GRID_TITLE,PRICE_GRID_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"price_grid"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=PRICE_GRID_TITLE,occupation_codes=["N4201"])
        expected={**row,"description":PRICE_GRID_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_recipe_cost_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import RECIPE_COST_TITLE,RECIPE_COST_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"recipe_cost"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=RECIPE_COST_TITLE,occupation_codes=["G1402"])
        expected={**row,"description":RECIPE_COST_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_rental_rotation_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import RENTAL_ROTATION_TITLE,RENTAL_ROTATION_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"rental_rotation"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=RENTAL_ROTATION_TITLE,occupation_codes=["D1234"])
        expected={**row,"description":RENTAL_ROTATION_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_channel_contribution_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import CHANNEL_CONTRIBUTION_TITLE,CHANNEL_CONTRIBUTION_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"channel_contribution"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=CHANNEL_CONTRIBUTION_TITLE,occupation_codes=["D1252"])
        expected={**row,"description":CHANNEL_CONTRIBUTION_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_complaint_queue_copy_preserves_identity_and_qualification_boundary(self):
        from profession_next_workflows import exact_metadata,enrich
        from titan_intelligence import COMPLAINT_QUEUE_TITLE,COMPLAINT_QUEUE_DESCRIPTION
        sku="FLUX-PY-INNOV-"+cp.digest(b'{"kind":"complaint_queue"}').upper()
        metadata=exact_metadata()
        row=p(1,sku=sku,title=COMPLAINT_QUEUE_TITLE,occupation_codes=["D1401"])
        expected={**row,"description":COMPLAINT_QUEUE_DESCRIPTION}
        self.assertEqual(enrich(row,metadata),expected)
        remote=Remote([])
        cp.publish_partitioned(remote,export([expected]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])
        for bad in [{**expected,"description":"Unverified claim"},{**expected,"payment_enabled":True},{**expected,"status":"technical_candidate"}]:
            with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
        self.assertEqual(remote.rows(),[expected])

    def test_exact_make_copy_partition_migration_preserves_commercial_identity(self):
        from profession_next_workflows import exact_metadata,exact_make_metadata,enrich,MAKE_LEGACY_COPY
        metadata=exact_metadata();editions=exact_make_metadata(metadata)
        import build_make_code
        self.assertEqual(len(editions),len(build_make_code.WORKFLOWS))
        for sku,(title,description,old_title) in editions.items():
            row={'sku':sku,'title':old_title,'brand':'LEVIF FLUX','family':'Make','status':'technical_candidate','payment_enabled':False,'sha256':'a'*64,'occupation_codes':['N1303'],'description':MAKE_LEGACY_COPY}
            existing=dict(row,price_cents=3900)
            expected=dict(existing,title=title,description=description)
            self.assertIn('import et exécution dans Make restent à valider',description)
            self.assertEqual(enrich(existing,metadata),expected)
            self.assertEqual(enrich(dict(existing,title='Titre manuel',description='Texte approuvé.'),metadata),dict(existing,title='Titre manuel',description='Texte approuvé.'))
            self.assertEqual(enrich(dict(existing,payment_enabled=True),metadata),dict(existing,payment_enabled=True))
            self.assertEqual(enrich(dict(existing,status='fixture_tested'),metadata),dict(existing,status='fixture_tested'))
            remote=Remote([existing])
            cp.publish_partitioned(remote,export([row]),factory.merge_public_feed)
            self.assertEqual(remote.rows(),[expected])
            corrected=enrich(row,metadata)
            cp.publish_partitioned(remote,export([corrected]),factory.merge_public_feed)
            self.assertEqual(remote.rows(),[expected])
            for bad in (dict(corrected,description='Rapport interne.'),dict(corrected,sku='FLUX-PY-INNOV-'+'A'*64+'-MAKE-V1'),dict(corrected,status='fixture_tested'),dict(corrected,payment_enabled=True)):
                with self.assertRaises(cp.PartitionError):cp.publish_partitioned(remote,export([bad]),factory.merge_public_feed)
            feed,result=factory.merge_public_feed(export([existing]),export([dict(row,sha256='b'*64)]))
            self.assertEqual(feed['products'],[existing]);self.assertEqual(result['version_conflicts'],[sku])

    def test_git_ref_update_is_fast_forward_only(self):
        gh=cp.Github("synthetic");head="a"*40;commit="b"*40
        with patch.object(gh,"call",side_effect=[{"tree":{"sha":"c"*40}},{"sha":"d"*40},{"sha":commit},{"object":{"sha":commit}}]) as api:
            gh.commit(head,{cp.MANIFEST:b'{}'})
        self.assertEqual(api.call_args_list[-1].args,("git/refs/heads/main","PATCH",{"sha":commit,"force":False}))
        self.assertEqual(api.call_args_list[-2].args[2]["parents"],[head])
    def test_wrapper_keeps_legacy_until_safe_cap_and_switches(self):
        with patch("catalog_partition.Github") as gh,patch("factory._publish_legacy_catalog") as legacy,patch("catalog_partition.publish_partitioned") as partitioned:
            gh.return_value.read.return_value=None;legacy.return_value={"remote_count":1}
            self.assertEqual(factory.publish_catalog(export([p(1)]))["remote_count"],1);partitioned.assert_not_called()
            legacy.side_effect=factory.CatalogCapacityError("full")
            factory.publish_catalog(export([p(1)]));partitioned.assert_called_once()
            gh.return_value.read.return_value=b"manifest";factory.publish_catalog(export([p(1)]));self.assertEqual(partitioned.call_count,2)

if __name__=="__main__":unittest.main()
