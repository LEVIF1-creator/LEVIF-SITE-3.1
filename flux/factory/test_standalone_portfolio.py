import hashlib,json,pathlib,shutil,sqlite3,tempfile,unittest
from contextlib import ExitStack,closing
from unittest.mock import patch
import standalone_portfolio as p,standalone_catalogue as c,standalone_web as quote,titan_innovation as i,titan_design,titan_build,build_utilities,factory,factory_control as control,titan_discovery

class PortfolioIntegration(unittest.TestCase):
    def test_exact_source_only_not_llm(self):
        import titan_local_design as design
        with tempfile.TemporaryDirectory() as name,closing(sqlite3.connect(':memory:')) as db:
            root=pathlib.Path(name).resolve()
            self.assertEqual(p.admit(db,root)['status'],'source_review_required')
            self.assertEqual(p.admit(db,factory.ROOT)['status'],'source_registered')
            self.assertTrue(p.source_verified(db))
            self.assertFalse(p.source_verified(db,root))
            self.assertNotIn(p.KIND,design.PRODUCTION_CANONICAL)
            with self.assertRaises(ValueError):design.stage_review(db,'arbitrary',p.CONTRACT,[],{})
            with self.assertRaises(ValueError):design.accept_candidate(db,'arbitrary',p.CONTRACT,[])
            self.assertNotEqual(p.IDENTITY,c.IDENTITY);self.assertNotEqual(p.IDENTITY,quote.IDENTITY)
            self.assertNotEqual(p.task_spec(),c.task_spec())
            links=db.execute('select domain_id,source_web,contract_id from web_capability_links').fetchall()
            self.assertTrue({'photographe','menuisier'}<=set(x[0] for x in links))
            self.assertEqual({x[2] for x in links},{p.IDENTITY})
            self.assertEqual(p.admit(db,factory.ROOT)['linked_domains'],len(links))
            self.assertEqual(db.execute('select count(*) from innovation_needs').fetchone()[0],1)
            db.execute("update web_capability_links set row_sha='bad' where domain_id='photographe'");db.commit()
            self.assertFalse(p.source_verified(db))

    @unittest.skipUnless(shutil.which('node'),'Node runtime unavailable')
    def test_native_pipeline_distinct_two_sites_and_no_duplicate(self):
        with tempfile.TemporaryDirectory() as name,ExitStack() as stack:
            state=pathlib.Path(name).resolve()
            stack.enter_context(patch.object(factory,'STATE',state))
            stack.enter_context(patch.object(factory,'titan_selftest',return_value=True))
            resources={'available_memory_bytes':8*control.GIB,'disk_free_bytes':15*control.GIB,'cpu_count':4,'load_per_cpu':0.0}
            stack.enter_context(patch.object(control,'resource_snapshot',return_value=resources))
            for attr in ('RULE_CONTRACTS','AGGREGATE_CONTRACTS','INTEGRITY_CONTRACTS','ALLOCATION_CONTRACTS','CURATED_WORKFLOW_CONTRACTS','PROGRAMS'):
                stack.enter_context(patch.object(build_utilities,attr,{}))
            stack.enter_context(patch.object(titan_discovery,'discover',return_value={'source_missing':True}))
            stack.enter_context(patch.object(titan_discovery,'discover_occupations',return_value={'source_missing':True}))
            import titan_profession_evidence
            stack.enter_context(patch.object(titan_profession_evidence,'sync_all',return_value={'status':'test_isolated'}))
            settings=control.defaults();settings['ollama']='off';settings['web']=True
            control.save(state,settings)
            factory.titan_plan()
            archive=state/'output'/p.DIRECTORY/(p.SKU+'.zip')
            catalogue=state/'output'/c.DIRECTORY/(c.SKU+'.zip')
            self.assertTrue(archive.is_file() and catalogue.is_file())
            actual=hashlib.sha256(archive.read_bytes()).hexdigest()
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:
                self.assertEqual(i.metrics(db,state,{})['manufactured_standalone_sites'],2)
                self.assertEqual(db.execute('select count(*) from titan_tasks where state="built"').fetchone()[0],2)
                self.assertEqual(p.verify(archive)['valid_cases'],p.CASES)
                self.assertNotEqual(actual,hashlib.sha256(catalogue.read_bytes()).hexdigest())
            factory.titan_plan()
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),actual)
            with closing(sqlite3.connect(state/'titan-queue.db')) as db:
                self.assertEqual(db.execute('select count(*) from titan_tasks').fetchone()[0],2)
            import pilot_qualification
            with patch.object(factory,'discover',return_value=[]),patch.object(pilot_qualification,'qualify_one_product'):
                factory.cycle(publish=False)
            feed=json.loads((state/'public-catalog.json').read_text(encoding='utf-8'))
            row=next(x for x in feed['products'] if x['sku']==p.SKU)
            self.assertEqual((row['family'],row['status'],row['payment_enabled'],row['sha256']),('Web','technical_candidate',False,actual))
            self.assertNotIn('occupation_codes',row)
            self.assertEqual(json.loads((state/'publication-status.json').read_text(encoding='utf-8'))['status'],'paused')
            print('Portfolio native SHA',actual,'catalogue distinct',c.SKU,'portfolio',p.SKU,flush=True)
if __name__=='__main__':unittest.main()
