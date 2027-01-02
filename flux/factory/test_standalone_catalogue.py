import json,sqlite3,tempfile,unittest,hashlib,copy,shutil
from pathlib import Path
from contextlib import ExitStack,closing
from unittest.mock import patch
import standalone_catalogue as c,standalone_web as quote,titan_innovation as i,titan_design,titan_build,build_utilities,factory,factory_control as control,titan_discovery

class CatalogueIntegration(unittest.TestCase):
    def test_source_receipt_requires_real_row_and_blocks_llm(self):
        import titan_local_design as design
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(':memory:')) as db:
            root=Path(d)
            self.assertEqual(c.admit(db,factory.ROOT)['status'],'source_registered')
            self.assertFalse(c.source_verified(db,root))
            self.assertEqual(c.admit(db,root)['status'],'source_missing')
            self.assertNotIn(c.KIND,design.PRODUCTION_CANONICAL)
            with self.assertRaises(ValueError):design.stage_review(db,'fake-job',c.CONTRACT,[],{})
            with self.assertRaises(ValueError):design.accept_candidate(db,'fake-job',c.CONTRACT,[])
            # Exact reviewed row remains valid after an additive revision.
            source=root/'flux/titan-next/taxonomy.json';source.parent.mkdir(parents=True)
            doc=json.loads((factory.ROOT/'flux/titan-next/taxonomy.json').read_text())
            doc['domains'].append({'id':'new-source-row'})
            source.write_text(json.dumps(doc),encoding='utf8')
            self.assertTrue(c.source_verified(db,root))
            self.assertNotEqual(c.source_snapshot(root),c.SOURCE_SHA)
            next(r for r in doc['domains'] if r['id']=='fleuriste')['name']='Bad'
            source.write_text(json.dumps(doc),encoding='utf8')
            self.assertFalse(c.source_verified(db,root))

    @unittest.skipUnless(shutil.which("node"),"Node runtime unavailable")
    def test_exact_source_queue_no_duplicate_and_no_quote_dependency(self):
        with tempfile.TemporaryDirectory() as d,patch.object(build_utilities,'PROGRAMS',{}),closing(sqlite3.connect(Path(d)/'titan-queue.db')) as db:
            root=Path(d)
            self.assertEqual(c.admit(db,root)['status'],'source_missing')
            self.assertEqual(c.admit(db,factory.ROOT)['status'],'source_registered')
            self.assertEqual(c.admit(db,factory.ROOT)['status'],'source_registered')
            self.assertEqual(db.execute('select count(*) from web_component_sources').fetchone()[0],1)
            self.assertEqual(i.evaluate_pending(db,root)['fixture_passed'],1)
            self.assertEqual(i.auto_review(db,{},{})['approved'],1)
            titan_design.seed(db);titan_design.seed(db)
            self.assertEqual(db.execute('select count(*) from titan_tasks').fetchone()[0],1)
            self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate,web_enabled=lambda:False),[])
            self.assertTrue(titan_build.run(db,root,factory.inspect,factory.privacy_gate)[0]['built'])
            archive=root/'output'/c.DIRECTORY/(c.SKU+'.zip')
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),'576d9d4da52fa47324b9a02db259b91cb13a9ab6b37dee487911cd1bbbcaa17a')
            import standalone_format as standalone
            print('DIAG raw=',repr(str(archive.absolute())),'resolved=',repr(str(archive.resolve())), 'raw_equal=',archive.resolve()==archive.absolute(),'hash=',hashlib.sha256(archive.read_bytes()).hexdigest(),'size=',archive.stat().st_size,'guard_raw=',standalone.current_digest(archive),'guard_canonical=',standalone.current_digest(archive.resolve()),'source=',c.source_snapshot(),'verified=',c.verified_identity(db),'queue=',db.execute("select state,artifact_sha256 from titan_tasks").fetchall(),flush=True)
            self.assertEqual(i.metrics(db,root,{})['manufactured_standalone_sites'],1)
            self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])
            # Local cycle exercises stock qualification and public metadata, without publishing.
            import pilot_qualification
            with patch.object(factory,'STATE',root),patch.object(factory,'discover',return_value=[]),patch.object(pilot_qualification,'qualify_one_product'),patch.object(control,'resource_snapshot',return_value={'available_memory_bytes':4*control.GIB,'disk_free_bytes':10*control.GIB,'cpu_count':4,'load_per_cpu':0.1}):
                factory.cycle(publish=False)
            feed=json.loads((root/'public-catalog.json').read_text())
            row=next(p for p in feed['products'] if p['sku']==c.SKU)
            self.assertEqual((row['family'],row['status'],row['payment_enabled'],row['description']),('Web','technical_candidate',False,c.DESCRIPTION))
            self.assertNotIn('occupation_codes',row)
            self.assertEqual(row['sha256'],hashlib.sha256(archive.read_bytes()).hexdigest())
            self.assertEqual(json.loads((root/'publication-status.json').read_text())['status'],'paused')
            with patch.object(factory,'STATE',root),patch.object(control,'private_staging_root',return_value=(root/'commerce-staging','disposable_test_directory')):
                stage=factory.stage_private_delivery()
            self.assertTrue(stage['items'],stage)
            row=next(p for p in stage['items'] if p['sku']==c.SKU)
            self.assertEqual(row['status'],'staged_exact_zip')
            self.assertFalse(row['sale_enabled']);self.assertTrue(row['commercial_review_required'])
            self.assertFalse(stage['payment_activation'])
            self.assertEqual((Path(stage['local_staging_root'])/row['object_key']).read_bytes(),archive.read_bytes())
            # Tampering the source receipt cannot qualify an arbitrary contract.
            db.execute("update web_component_sources set coverage='all'");db.commit()
            self.assertFalse(c.verified_identity(db))
            self.assertEqual(i.metrics(db,root,{})['manufactured_standalone_sites'],0)

    @unittest.skipUnless(shutil.which("node"),"Node runtime unavailable")
    def test_public_guide_exact_version_only(self):
        import subprocess,re
        html=(factory.ROOT/'flux/marketplace/produit.html').read_text(encoding='utf8')
        script=next(s for s in re.findall(r'<script>(.*?)</script>',html,re.S) if 'function renderExample(p)' in s)
        script=script[:script.index('(async()=>{try{const r=await fetch')]
        harness=r"""
const assert=require('node:assert/strict'),vm=require('node:vm');
const {script,p}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
function render(p){let m={};function el(){return{children:[],textContent:'',hidden:true,value:'',events:{},append(...a){this.children.push(...a)},addEventListener(k,f){this.events[k]=f}}}const document={getElementById:k=>m[k]??=el(),createElement:()=>el()};for(const k of ['buy','example'])document.getElementById(k);vm.runInNewContext(script+'\nrender(p,null);',{document,location:{search:'?sku='+p.sku},URLSearchParams,URL,Intl,p});return m}
let m=render(p);assert.match(m.steps.children[0].textContent,/CONFIGURER/);assert.match(m['example-output'].textContent,/1 résultat/);assert.equal(m.buy.hidden,true);let n=render({...p,sha256:'0'.repeat(64)});assert.equal(n.example.hidden,true);assert.equal(n.buy.hidden,true);
"""
        row={'sku':c.SKU,'title':c.TITLE,'family':'Web','status':'technical_candidate','payment_enabled':False,'sha256':'576d9d4da52fa47324b9a02db259b91cb13a9ab6b37dee487911cd1bbbcaa17a'}
        subprocess.run(['node','-e',harness],input=json.dumps({'script':script,'p':row}).encode(),check=True,timeout=15)

    @unittest.skipUnless(shutil.which("node"),"Node runtime unavailable")
    def test_real_titan_plan_admission_and_build(self):
        with tempfile.TemporaryDirectory() as d,ExitStack() as stack:
            state=Path(d)
            stack.enter_context(patch.object(factory,'STATE',state))
            stack.enter_context(patch.object(factory,'titan_selftest',return_value=True))
            stack.enter_context(patch.object(control,'resource_snapshot',return_value={'available_memory_bytes':8*control.GIB,'disk_free_bytes':15*control.GIB,'cpu_count':4,'load_per_cpu':0.0}))
            for name in ('RULE_CONTRACTS','AGGREGATE_CONTRACTS','INTEGRITY_CONTRACTS','ALLOCATION_CONTRACTS','CURATED_WORKFLOW_CONTRACTS','PROGRAMS'):
                stack.enter_context(patch.object(build_utilities,name,{}))
            stack.enter_context(patch.object(titan_discovery,'discover',return_value={'source_missing':True}))
            stack.enter_context(patch.object(titan_discovery,'discover_occupations',return_value={'source_missing':True}))
            import titan_profession_evidence
            stack.enter_context(patch.object(titan_profession_evidence,'sync',return_value={'status':'test_isolated'}))
            settings=control.defaults();settings['ollama']='off';settings['web']=True
            control.save(state,settings)
            factory.titan_plan()
            archive=state/'output'/c.DIRECTORY/(c.SKU+'.zip')
            self.assertTrue(archive.exists())
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:
                import standalone_format as standalone
                print('DIAG raw=',repr(str(archive.absolute())),'resolved=',repr(str(archive.resolve())), 'raw_equal=',archive.resolve()==archive.absolute(),'hash=',hashlib.sha256(archive.read_bytes()).hexdigest(),'size=',archive.stat().st_size,'guard_raw=',standalone.current_digest(archive),'guard_canonical=',standalone.current_digest(archive.resolve()),'source=',c.source_snapshot(),'verified=',c.verified_identity(db),'queue=',db.execute("select state,artifact_sha256 from titan_tasks").fetchall(),flush=True)
                self.assertEqual(i.metrics(db,state,{})['manufactured_standalone_sites'],1)
                self.assertEqual(db.execute('select count(*) from titan_tasks where state="built"').fetchone()[0],1)
            digest=hashlib.sha256(archive.read_bytes()).hexdigest()
            factory.titan_plan()
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),digest)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:self.assertEqual(db.execute('select count(*) from titan_tasks').fetchone()[0],1)

if __name__=='__main__':unittest.main()
