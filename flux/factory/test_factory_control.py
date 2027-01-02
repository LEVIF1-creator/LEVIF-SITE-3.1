import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
import factory_control as control
import factory

class ControlTests(unittest.TestCase):

    @unittest.skipUnless(__import__("os").environ.get("GITHUB_ACTIONS")=="true", "Native browser acceptance on disposable CI only")
    def test_browser_acceptance_real_chrome(self):
        import browser_acceptance
        self.assertEqual(len(browser_acceptance.run()),8)


    def test_isolated_ollama_recovery_and_persistent_cooldown(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            settings=control.defaults()
            settings["ollama"]="on"
            runner=root/"run-flux-ollama.ps1"
            runner.write_text("# existing test runner",encoding="utf-8")
            with patch.object(control,"_flux_ollama_port_open",return_value=False), patch.object(control,"_start_registered_flux_ollama",return_value="start_requested") as start:
                result=control.recover_local_ollama(root,settings,platform="nt")
                self.assertEqual(result["status"],"start_requested")
                self.assertEqual(json.loads((root/"ollama-recovery.json").read_text())["status"],"start_requested")
                self.assertEqual(start.call_args.args[0],runner.resolve())
                self.assertEqual(control.recover_local_ollama(root,settings,platform="nt")["status"],"cooldown")
                start.assert_called_once()
            with patch.object(control,"_flux_ollama_port_open",return_value=True), patch.object(control,"_start_registered_flux_ollama") as start:
                self.assertEqual(control.recover_local_ollama(root,settings,platform="nt")["status"],"port_open_unverified")
                start.assert_not_called()
            settings["ollama"]="off"
            with patch.object(control,"_flux_ollama_port_open") as probe:
                self.assertEqual(control.recover_local_ollama(root,settings,platform="nt")["status"],"operator_disabled")
                probe.assert_not_called()
            settings["ollama"]="on"
            runner.unlink()
            with patch.object(control,"_flux_ollama_port_open",return_value=False), patch.object(control,"_start_registered_flux_ollama") as start:
                self.assertEqual(control.recover_local_ollama(root,settings,platform="nt")["status"],"runner_missing")
                start.assert_not_called()
                self.assertEqual(control.recover_local_ollama(root,settings,platform="posix")["status"],"not_windows")
                start.assert_not_called()

    def test_ollama_scheduler_only_existing_dedicated_task(self):
        import subprocess
        runner=Path("run-flux-ollama.ps1").resolve()
        result=subprocess.CompletedProcess([],0,stdout="task_not_ready\n",stderr="")
        with patch.object(subprocess,"run",return_value=result) as invoke:
            self.assertEqual(control._start_registered_flux_ollama(runner),"task_not_ready")
            args,kwargs=invoke.call_args
            script=args[0][-1]
            self.assertIn("LEVIF FLUX OLLAMA",script)
            self.assertIn("11435",script)
            self.assertIn("task_identity_mismatch",script)
            self.assertIn("IgnoreNew",script)
            self.assertNotIn("Stop-ScheduledTask",script)
            self.assertNotIn("Register-ScheduledTask",script)
            self.assertEqual(kwargs["env"]["FLUX_EXPECTED_OLLAMA_RUNNER"],str(runner))
        with patch.object(subprocess,"run",side_effect=subprocess.TimeoutExpired("powershell",20)):
            self.assertEqual(control._start_registered_flux_ollama(runner),"scheduler_unavailable")
        result=subprocess.CompletedProcess([],1,stdout="start_requested\n",stderr="failure")
        with patch.object(subprocess,"run",return_value=result):
            self.assertEqual(control._start_registered_flux_ollama(runner),"scheduler_error")

    def assert_private_candidate(self,item,archive):
        result=factory.stage_private_delivery()
        row=next(x for x in result["items"] if x["sku"]==item["sku"])
        self.assertEqual(row["status"],"staged_exact_zip",row)
        self.assertEqual(row["qualification_status"],item["status"])
        self.assertEqual(row["pending_checks"],item["pending_checks"])
        self.assertFalse(row["sale_enabled"])
        self.assertTrue(row["commercial_review_required"])
        self.assertEqual((Path(result["local_staging_root"])/row["object_key"]).read_bytes(),archive.read_bytes())

    def test_roundtrip_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            c=control.load(root)
            self.assertTrue(control.enabled(c,"make"))
            c["modules"]["make"]=False
            c["batch"]=40
            c["ollama"]="off"
            control.save(root,c)
            c=control.load(root)
            self.assertFalse(control.enabled(c,"make"))
            self.assertEqual(c["batch"],40)
            self.assertFalse(control.ollama_enabled(c,root))
            (root/"factory-control.json").write_text("{")
            self.assertTrue(control.load(root)["paused"])
            self.assertTrue(control.load(root)["invalid"])
            c=control.defaults()
            c["batch"]=1000
            with self.assertRaises(ValueError):control.save(root,c)
    def test_global_pause_and_resume_real_dispatch(self):
        with tempfile.TemporaryDirectory() as d, patch.object(factory,"STATE",Path(d)), patch.object(factory,"titan_plan") as design, patch.object(factory,"progressive") as production, patch.object(factory,"cycle") as inventory, patch.object(factory,"titan_storage_audit"), patch.object(factory,"commerce_audit"), patch.object(factory,"sales_preparation"), patch.object(factory,"titan_capacity_audit"):
            c=control.defaults()
            c["paused"]=True
            control.save(d,c)
            factory.integrated_cycle()
            design.assert_not_called()
            production.assert_not_called()
            inventory.assert_not_called()
            self.assertEqual(json.loads((Path(d)/"integrated-cycle.json").read_text())["phase"],"paused")
            c["paused"]=False
            c["modules"]["production"]=False
            c["modules"]["publication"]=False
            control.save(d,c)
            factory.integrated_cycle()
            design.assert_called_once()
            production.assert_not_called()
            inventory.assert_called_once_with(publish=False)
            self.assertEqual(json.loads((Path(d)/"integrated-cycle.json").read_text())["stages"]["production"]["status"],"paused")
    def test_partial_family_failure_retries_without_stopping_other_stages(self):
        import sqlite3, subprocess, sys
        from contextlib import closing
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d, patch.object(factory,"STATE",Path(d)), patch.object(factory.shutil,"disk_usage",return_value=SimpleNamespace(free=4*1024**3)):
            # Use an actual existing builder and its output, but make the first
            # subprocess fail, without network, credentials or other families.
            root=Path(d)
            settings=control.defaults()
            for family in ("utilities","python","web","make","apps"):
                settings["modules"][family]=(family=="utilities")
            control.save(root,settings)
            real_run=subprocess.run
            attempts=[]
            def run_once(*args,**kwargs):
                attempts.append(1)
                if len(attempts)==1:
                    raise subprocess.CalledProcessError(1,args[0],stderr="ValueError: fixture")
                command=list(args[0])
                command[2]="import build_utilities,sys,json; from pathlib import Path; sku,spec=next(iter(build_utilities.PROGRAMS.items())); build_utilities.build_one(Path(sys.argv[2]),sku,spec); print(json.dumps({'built':1}))"
                return real_run(command,**kwargs)
            with patch("factory_desktop.install_shortcut",return_value="exists"), patch.object(factory.subprocess,"run",side_effect=run_once), patch.object(factory,"titan_plan"), patch.object(factory,"cycle") as inventory, patch.object(factory,"titan_storage_audit"), patch.object(factory,"commerce_audit"), patch.object(factory,"sales_preparation"), patch.object(factory,"titan_capacity_audit"), patch.object(factory,"throughput_report"):
                with patch.object(sys,"argv",["factory.py","--progressive"]):
                    self.assertEqual(factory.main(),1)
                report=json.loads((root/"integrated-cycle.json").read_text())
                self.assertEqual(report["stages"]["production"]["failed_families"],["utilities"])
                inventory.assert_called_once()
                with closing(sqlite3.connect(root/"factory.db")) as db, db:
                    self.assertEqual(db.execute("SELECT attempts FROM retry_state").fetchone()[0],1)
                    db.execute("UPDATE retry_state SET next_retry=0")
                with patch.object(sys,"argv",["factory.py","--progressive"]):
                    self.assertEqual(factory.main(),0)
                self.assertEqual(len(attempts),2)
                self.assertTrue(any((root/"output"/"utilities").rglob("*.zip")))
                self.assertEqual(inventory.call_count,2)
                with closing(sqlite3.connect(root/"factory.db")) as db, db:
                    self.assertEqual(db.execute("SELECT count(*) FROM retry_state").fetchone()[0],0)

    def test_innovation_selftest_shards_cover_every_discovered_test_exactly_once(self):
        def flatten(suite):
            for test in suite:
                if isinstance(test,unittest.TestSuite):yield from flatten(test)
                else:yield test.id()
        loader=unittest.TestLoader()
        actual=list(flatten(loader.loadTestsFromName("test_titan_innovation")))
        self.assertFalse(loader.errors)
        wanted=[target for shard in factory.TITAN_INNOVATION_SHARDS.values() for target in shard]
        self.assertEqual(sorted(wanted),sorted(actual))
        self.assertEqual(len(wanted),len(set(wanted)))
        self.assertEqual(factory.TITAN_INNOVATION_SHARDS['test_titan_innovation_curated'],('test_titan_innovation.InnovationTests.test_curated_workflow_batch_and_restart',))
        self.assertNotIn('test_titan_innovation',factory.TITAN_SELFTEST_SUITES)
        self.assertEqual(set(factory.TITAN_SELFTEST_SUITES)-set(factory.TITAN_INNOVATION_SHARDS),{'test_titan_queue','test_titan_intelligence','test_titan_discovery','test_titan_objects','test_titan_exact_review','test_titan_literal_compare','test_titan_profession_evidence','test_titan_official_sources','test_titan_onet_sources','test_titan_source_relations','test_titan_capability_scheduler','test_titan_esco_evidence_registry','test_esco_activity_filter','test_titan_web_source_registry','test_standalone_catalogue','test_standalone_portfolio','test_titan_dataflow','test_titan_typed_ratio','test_titan_storage','test_quality_budget'})

    def test_innovation_shards_require_exact_count_and_resume_failed_shard(self):
        from types import SimpleNamespace
        import subprocess
        names=tuple(factory.TITAN_INNOVATION_SHARDS)
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"TITAN_SELFTEST_SUITES",names),patch.object(factory,"titan_selftest_fingerprint",return_value="revision"),patch.object(factory.subprocess,"run") as run:
            def ok(n):return SimpleNamespace(returncode=0,stderr=f"Ran {n} tests in 0.1s\nOK\n".encode())
            run.side_effect=[ok(1),subprocess.TimeoutExpired('shard',300)]
            self.assertFalse(factory.titan_selftest());self.assertEqual(run.call_args_list[0].kwargs['timeout'],600)
            self.assertEqual(tuple(run.call_args_list[0].args[0][3:]),factory.TITAN_INNOVATION_SHARDS[names[0]])
            run.reset_mock();run.side_effect=[ok(1)]
            self.assertFalse(factory.titan_selftest())
            report=json.loads((Path(d)/'titan-selftest.json').read_text());self.assertEqual(report['status'],'failed');self.assertEqual(report['tests_run'],1)
            self.assertFalse((Path(d)/'titan-selftest.sha256').exists())
            run.reset_mock();run.side_effect=[ok(len(factory.TITAN_INNOVATION_SHARDS[n])) for n in names[1:]]
            self.assertTrue(factory.titan_selftest())
            self.assertEqual([tuple(x.args[0][3:]) for x in run.call_args_list],[factory.TITAN_INNOVATION_SHARDS[n] for n in names[1:]])
            self.assertEqual(json.loads((Path(d)/'titan-selftest.json').read_text())['tests_run'],sum(map(len,factory.TITAN_INNOVATION_SHARDS.values())))

    def test_selftest_timeout_resumes_completed_suites_and_invalidates_changed_revision(self):
        import subprocess
        from types import SimpleNamespace
        names=("suite_one","suite_two","suite_three")
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"TITAN_SELFTEST_SUITES",names),patch.object(factory,"titan_selftest_fingerprint",return_value="revision_one") as revision,patch.object(factory.subprocess,"run") as run:
            root=Path(d)
            ok=SimpleNamespace(returncode=0,stderr=b"Ran 2 tests in 0.1s\nOK\n")
            run.side_effect=[ok,subprocess.TimeoutExpired("suite_two",300)]
            self.assertFalse(factory.titan_selftest())
            report=json.loads((root/"titan-selftest.json").read_text())
            self.assertEqual(report["status"],"timeout")
            self.assertEqual(report["active_suite"],"suite_two")
            self.assertTrue(report["suites"]["suite_one"]["passed"])
            self.assertFalse((root/"titan-selftest.sha256").exists())
            run.reset_mock()
            run.side_effect=[ok,ok]
            self.assertTrue(factory.titan_selftest())
            self.assertEqual([x.args[0][-1] for x in run.call_args_list],["suite_two","suite_three"])
            self.assertEqual(run.call_args_list[0].kwargs["timeout"],600)
            report=json.loads((root/"titan-selftest.json").read_text())
            self.assertTrue(report["passed"])
            self.assertEqual(report["tests_run"],6)
            run.reset_mock()
            run.side_effect=None
            self.assertTrue(factory.titan_selftest())
            run.assert_not_called()
            revision.return_value="revision_two"
            run.return_value=SimpleNamespace(returncode=1,stderr=b"Ran 1 test in 0.1s\nFAIL: fixture\n")
            self.assertFalse(factory.titan_selftest())
            self.assertEqual(run.call_args.args[0][-1],"suite_one")
            self.assertEqual((root/"titan-selftest.sha256").read_text(),"revision_one")
            report=json.loads((root/"titan-selftest.json").read_text())
            self.assertFalse(report["passed"])
            self.assertEqual(report["status"],"failed")

    def test_individual_family_dispatch(self):
        with tempfile.TemporaryDirectory() as d, patch.object(factory,"STATE",Path(d)), patch.object(factory.subprocess,"run") as run:
            c=control.defaults()
            for family in ("utilities","python","web","make","apps"):c["modules"][family]=False
            factory.progressive(c)
            run.assert_not_called()
            status=json.loads((Path(d)/"family-status.json").read_text())
            self.assertTrue(all(v["status"]=="paused" for v in status["families"].values()))
    def test_ollama_explicit_override(self):
        with tempfile.TemporaryDirectory() as d:
            c=control.defaults()
            c["ollama"]="on"
            self.assertTrue(control.ollama_enabled(c,d))
            c["paused"]=True
            self.assertFalse(control.ollama_enabled(c,d))

    def test_qualification_evidence_on_real_archive(self):
        import build_utilities
        with tempfile.TemporaryDirectory() as d, patch.object(factory,"STATE",Path(d)), patch.object(factory,"discover",return_value=[]):
            root=Path(d)
            out=root/"output"/"utilities"
            out.mkdir(parents=True)
            sku,spec=next(iter(build_utilities.PROGRAMS.items()))
            build_utilities.build_one(out,sku,spec)
            factory.cycle(publish=False)
            queue=json.loads((root/"qualification-queue.json").read_text())
            self.assertEqual(queue["counts"],{"business_review":1})
            item=queue["items"][0]
            self.assertEqual(item["sku"],sku)
            self.assertFalse(item["sale_enabled"])
            self.assertIn("license_review",item["pending_checks"])
            self.assertIn("privacy_review",item["pending_checks"])
            self.assertIn("private_delivery_test",item["pending_checks"])
            evidence=item["evidence"][0]
            self.assertTrue(evidence["archive_integrity_passed"])
            self.assertTrue(evidence["privacy_screen_passed"])
            self.assertFalse(evidence["license_file_present"])
            self.assertEqual(len(evidence["runtime_checks"]),6)
            self.assertEqual(evidence["sha256"],item["archive_digests"][0])
            self.assertEqual(evidence["input_columns"],spec[0].split(","))
            public=json.loads((root/"public-catalog.json").read_text())["products"][0]
            self.assertNotIn("evidence",public)
            self.assertFalse(public["payment_enabled"])
            self.assertEqual(json.loads((root/"metrics.json").read_text())["commercially_qualified"],0)

    def test_private_staging_exact_archive_and_no_overwrite(self):
        import build_utilities,hashlib
        with tempfile.TemporaryDirectory() as d, patch.object(factory,"STATE",Path(d)), patch.object(factory,"discover",return_value=[]):
            root=Path(d)
            out=root/"output"/"utilities"
            out.mkdir(parents=True)
            sku,spec=next(iter(build_utilities.PROGRAMS.items()))
            build_utilities.build_one(out,sku,spec)
            factory.cycle(publish=False)
            source=out/(sku+".zip")
            original=source.read_bytes()
            digest=hashlib.sha256(original).hexdigest()
            self.assertEqual(factory.stage_private_delivery(limit=0)["counts"],{"queued":1})
            self.assertEqual(factory.stage_private_delivery()["counts"],{"staged_exact_zip":1})
            dest=root/"commerce-staging"/"objects"/(digest+".zip")
            self.assertEqual(dest.read_bytes(),original)
            self.assertEqual(factory.stage_private_delivery()["counts"],{"staged_exact_zip":1})
            self.assertEqual(len(list(dest.parent.glob("*.zip"))),1)
            dest.write_bytes(b"corrupted")
            self.assertEqual(factory.stage_private_delivery()["counts"],{"object_conflict":1})
            self.assertEqual(dest.read_bytes(),b"corrupted")
            self.assertEqual(source.read_bytes(),original)
            dest.unlink()
            source.write_bytes(b"changed")
            self.assertEqual(factory.stage_private_delivery()["counts"],{"source_changed":1})
            self.assertFalse(dest.exists())
            with patch.object(factory,"ROOT",root):
                self.assertEqual(factory.stage_private_delivery()["status"],"external_private_data_required")
            self.assertFalse(json.loads((root/"delivery-staging.json").read_text())["commercial_release"])

    @unittest.skipUnless(__import__('os').name=='nt' and __import__('shutil').which('node'),'Windows and Node private archive runtime')
    def test_encrypted_revision_stays_out_of_transfer_manifest(self):
        self._assert_encrypted_revision('SHIPMENT-WEIGHT-BINNING','legacy-fast3',25000,25000,10)

    @unittest.skipUnless(__import__('os').name=='nt' and __import__('shutil').which('node'),'Windows and Node private archive runtime')
    def test_promotional_revision_stays_out_of_transfer_manifest(self):
        self._assert_encrypted_revision('ECOM-PROMOTION-MARGIN','legacy-pro3',5000,5000,17)

    def _assert_encrypted_revision(self,name,tag,input_rows,output_rows,checks):
        import hashlib,zipfile,archive_key_windows as keys,legacy_titan_qualification as legacy
        p=legacy.PROFILES[name];sku=p['sku']
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();stage=root/'commerce-staging';objects=stage/'objects';objects.mkdir(parents=True)
            revision_root=root/'legacy-titan-revisions';revision_root.mkdir()
            v1=objects/'original.zip'
            with zipfile.ZipFile(v1,'w') as z:z.writestr('README.txt','original fixture')
            digest=hashlib.sha256(v1.read_bytes()).hexdigest();obj=objects/(digest+'.zip');v1.rename(obj)
            revision=revision_root/(sku+'-'+tag+'.zip')
            with zipfile.ZipFile(revision,'w') as z:z.writestr('README.txt','optimized fixture')
            new_hash=hashlib.sha256(revision.read_bytes()).hexdigest()
            item={'sku':sku,'sha256':digest,'status':'staged_exact_zip','object_key':'objects/'+digest+'.zip','sale_enabled':False,'commercial_review_required':True}
            manifest=stage/'delivery-staging.json';manifest.write_text(json.dumps({'schema':1,'items':[item],'commercial_release':False,'payment_activation':False}))
            old=manifest.read_bytes()
            staging={'transfer_manifest_status':'ready','local_staging_root':str(stage),'items':[item]}
            receipt=[name,sku,digest,new_hash,input_rows,output_rows,100,checks]
            with patch.object(factory,'STATE',root),patch.object(keys,'explicitly_enabled',return_value=True),patch.object(keys,'resolve_key',return_value=('ready','aa'*32)),patch.object(legacy,'verified_receipts',return_value=[receipt]):
                result=factory.encrypted_staging_preflight(staging)
                self.assertEqual(result['counts'].get('encrypted'),1)
                self.assertEqual(result['counts'].get('revision_encrypted'),1)
                self.assertFalse(result['payment_enabled'])
                for version,key in [('v1',digest),(tag,new_hash)]:
                    ident=hashlib.sha256(json.dumps([sku,version,key],separators=(',',':')).encode()).hexdigest()
                    encrypted=stage/'encrypted'/(ident+'.fluxenc')
                    proof=json.loads((stage/'encrypted'/(ident+'.json')).read_text())
                    self.assertTrue(encrypted.is_file())
                    self.assertEqual((proof['sku'],proof['version'],proof['sha256'],proof['paymentEnabled']),(sku,version,key,False))
                self.assertEqual(manifest.read_bytes(),old)
                result=factory.encrypted_staging_preflight(staging)
                self.assertEqual(result['counts'].get('revision_verified_existing'),1)
                self.assertEqual(manifest.read_bytes(),old)
                revision.write_bytes(b'changed')
                result=factory.encrypted_staging_preflight(staging)
                self.assertEqual(result['counts'].get('revision_deferred'),1)
                self.assertEqual(manifest.read_bytes(),old)

    def test_desktop_stages_without_claiming_gui_validation(self):
        import build_utilities,zipfile
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"discover",return_value=[]):
            root=Path(d);out=root/"output"/"utilities";out.mkdir(parents=True)
            sku,spec=next(iter(build_utilities.PROGRAMS.items()))
            build_utilities.build_one(out,sku,spec)
            # Synthetic candidate wrapper: the real CLI fixture is preserved,
            # but this test must never imply a verified desktop GUI.
            edition=out/(sku+"-DESKTOP-V1.zip")
            with zipfile.ZipFile(out/(sku+".zip")) as src,zipfile.ZipFile(edition,"w") as dst:
                for name in src.namelist():dst.writestr(name,src.read(name))
                dst.writestr("desktop.py","# GUI candidate fixture only\n")
            factory.cycle(publish=False)
            queue=json.loads((root/"qualification-queue.json").read_text())
            item=next(x for x in queue["items"] if x["sku"]==edition.stem)
            self.assertEqual(item["status"],"desktop_candidate_gui_review_required")
            self.assertIn("windows_gui_test",item["pending_checks"])
            self.assert_private_candidate(item,edition)

    def test_staging_rejects_missing_or_mismatched_evidence(self):
        import build_utilities
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"discover",return_value=[]):
            root=Path(d); out=root/"output"/"utilities"; out.mkdir(parents=True)
            sku,spec=next(iter(build_utilities.PROGRAMS.items()))
            build_utilities.build_one(out,sku,spec)
            factory.cycle(publish=False)
            report=root/"report.json"; inventory=json.loads(report.read_text())
            item=inventory["inventory"][0]; item["runtime_checks"]=[]
            control.atomic_json(report,inventory)
            self.assertEqual(factory.stage_private_delivery()["counts"],{"source_unavailable":1})
            self.assertFalse(any((root/"commerce-staging"/"objects").glob("*.zip")))
            factory.cycle(publish=False)
            inventory=json.loads(report.read_text());inventory["inventory"][0]["status"]="site_candidate_browser_review_required"
            control.atomic_json(report,inventory)
            self.assertEqual(factory.stage_private_delivery()["counts"],{"source_unavailable":1})
            self.assertFalse(any((root/"commerce-staging"/"objects").glob("*.zip")))

    def test_legacy_checkout_stages_outside_git(self):
        import build_utilities,hashlib
        with tempfile.TemporaryDirectory() as d:
            checkout=Path(d)/"checkout"
            (checkout/".git").mkdir(parents=True)
            state=checkout/"TITAN-DATA"
            out=state/"output"/"utilities"
            out.mkdir(parents=True)
            sku,spec=next(iter(build_utilities.PROGRAMS.items()))
            build_utilities.build_one(out,sku,spec)
            original=(out/(sku+".zip")).read_bytes()
            digest=hashlib.sha256(original).hexdigest()
            with patch.object(factory,"STATE",state),patch.object(factory,"ROOT",checkout),patch.object(factory,"discover",return_value=[]):
                factory.cycle(publish=False)
                result=factory.stage_private_delivery()
                self.assertEqual(result["storage_location"],"external_checkout_sibling")
                self.assertEqual(result["counts"],{"staged_exact_zip":1})
                target=Path(result["local_staging_root"])
                self.assertFalse(target.is_relative_to(checkout))
                self.assertEqual((target/"objects"/(digest+".zip")).read_bytes(),original)
                self.assertEqual(factory.stage_private_delivery()["counts"],{"staged_exact_zip":1})
                self.assertEqual((out/(sku+".zip")).read_bytes(),original)
                self.assertFalse((state/"commerce-staging").exists())
                self.assertFalse(result["commercial_release"])
                manifest=json.loads((target/"delivery-staging.json").read_text())
                self.assertEqual(result["transfer_manifest_status"],"ready")
                self.assertEqual(manifest["items"][0]["sha256"],digest)
                self.assertNotIn("local_staging_root",manifest)
                self.assertFalse(manifest["payment_activation"])

    def test_throughput_distinguishes_stagnation_and_missing_data(self):
        import time
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)):
            root=Path(d)
            started=time.time()-1
            stages={"design_and_build":{"status":"returned"},"inventory_and_publication":{"status":"returned"}}
            control.atomic_json(root/"metrics.json",{"timestamp":time.time(),"unique_skus":357,"functional_candidates":54,"commercially_qualified":0})
            control.atomic_json(root/"titan-plan.json",{"generated_at":time.time(),"innovation":{"manufactured_products":11,"verified_experimental_archives":65,"needs":{"business_review_pending":65}},"discovery":{"complete":True},"last_batch":[]})
            a=factory.throughput_report(stages,started)
            self.assertIsNone(a["delta"]["manufactured_products"])
            b=factory.throughput_report(stages,started)
            self.assertEqual(b["delta"]["manufactured_products"],0)
            self.assertEqual(b["cycles_without_growth"],1)
            self.assertIn("business_review_pending",b["reasons"])
            control.atomic_json(root/"metrics.json",{"timestamp":time.time(),"unique_skus":365,"functional_candidates":54,"commercially_qualified":0})
            variants=factory.throughput_report(stages,started)
            self.assertEqual(variants["delta"]["unique_skus"],8)
            self.assertEqual(variants["delta"]["manufactured_products"],0)
            self.assertEqual(variants["cycles_without_growth"],2)
            c=factory.throughput_report({},started)
            self.assertIsNone(c["delta"]["manufactured_products"])
            self.assertEqual(c["cycles_without_growth"],0)


    @unittest.skipUnless(__import__('os').name=='nt' and __import__('shutil').which('node'),'Windows and Node private archive runtime')
    def test_websafe2_encrypted_without_transfer_approval(self):
        self._assert_product_ui_revision_encryption('FLUX-PY-INNOV-'+'A'*64+'-WEBAPP-V1','websafe2')

    @unittest.skipUnless(__import__('os').name=='nt' and __import__('shutil').which('node'),'Windows and Node private archive runtime')
    def test_sitesafe2_encrypted_without_transfer_approval(self):
        self._assert_product_ui_revision_encryption('FLUX-PY-BACKUP-AGE-001-SITE-V1','sitesafe2')

    def _assert_product_ui_revision_encryption(self,sku,version):
        import hashlib,zipfile,archive_key_windows as keys,build_apps
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();stage=root/'commerce-staging';stage.mkdir();(stage/'objects').mkdir()
            candidate=root/'ui-revised.zip'
            with zipfile.ZipFile(candidate,'w') as archive:archive.writestr('README.txt','synthetic UI revision')
            digest=hashlib.sha256(candidate.read_bytes()).hexdigest()
            manifest=stage/'delivery-staging.json';manifest.write_text(json.dumps({'schema':1,'items':[],'commercial_release':False,'payment_activation':False}))
            original=manifest.read_bytes();staging={'transfer_manifest_status':'ready','local_staging_root':str(stage),'items':[]}
            with patch.object(factory,'STATE',root),patch.object(keys,'explicitly_enabled',return_value=True),patch.object(keys,'resolve_key',return_value=('ready','aa'*32)),patch.object(build_apps,'private_ui_candidates',return_value=[(sku,version,digest,candidate)]):
                result=factory.encrypted_staging_preflight(staging)
                self.assertEqual(result['counts'].get('revision_encrypted'),1);self.assertFalse(result['payment_enabled'])
                ident=hashlib.sha256(json.dumps([sku,version,digest],separators=(',',':')).encode()).hexdigest()
                proof=json.loads((stage/'encrypted'/(ident+'.json')).read_text());self.assertEqual((proof['sku'],proof['version'],proof['sha256'],proof['paymentEnabled']),(sku,version,digest,False))
                self.assertEqual(manifest.read_bytes(),original)
                result=factory.encrypted_staging_preflight(staging);self.assertEqual(result['counts'].get('revision_verified_existing'),1)
                candidate.write_bytes(b'changed');self.assertEqual(factory.encrypted_staging_preflight(staging)['counts'].get('revision_deferred'),1);self.assertEqual(manifest.read_bytes(),original)

    @unittest.skipUnless(__import__('shutil').which('node'),'Node needed for local UI state test')
    def test_webapp_ui_revision_old_results_never_exported(self):
        import sqlite3,zipfile,hashlib,build_apps,build_utilities,archive_key_windows as keys
        from contextlib import closing
        sku='FLUX-PY-INNOV-0220E5592CCB1DCEADB263FA449C5AC759C92C98DEBCAA06067FB4F8FCCC9021'
        spec=build_utilities.CURATED_WORKFLOWS['PURCHASE-THREE-WAY-MATCH']
        old=build_apps.webapp_members(sku,spec);safe=build_apps.safe_ui_members(sku,spec,old)
        self.assertEqual(old['app.py'],safe['app.py']);self.assertEqual(old['example.csv'],safe['example.csv'])
        self.assertIn('Rapprochement commandes'.encode(),safe['index.html'])
        self.assertEqual(build_apps.verify_ui_state(safe),7)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();out=root/'output'/'local-webapps';out.mkdir(parents=True)
            source=out/(sku+'-WEBAPP-V1.zip');dest=root/'private-ui.zip'
            with zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as z:
                for name,data in old.items():z.writestr(name,data)
            original=source.read_bytes();digest=hashlib.sha256(original).hexdigest()
            # Unit-test-only private path substitute: native production still
            # uses the checked external directory and refuses checkout paths.
            with closing(sqlite3.connect(root/'titan-queue.db')) as db,patch.object(build_apps,'ui_revision_path',return_value=dest),patch.object(keys,'private_path',side_effect=lambda p:Path(p).resolve()):
                self.assertTrue(build_apps.upgrade_existing_ui(db,root,source,sku,spec,digest,factory.inspect,factory.privacy_gate))
                self.assertEqual(source.read_bytes(),original);self.assertTrue(dest.is_file())
                receipt=build_apps.ui_revision_receipts(root);self.assertEqual(len(receipt),1);self.assertEqual(receipt[0][3:5],(12,7))
                candidate=dest.read_bytes();proof=build_apps.ui_revision_snapshot(root,100);self.assertEqual(proof['passed'],1)
                self.assertEqual(build_apps.private_ui_candidates(root)[0][1],'websafe2')
                self.assertFalse(build_apps.upgrade_existing_ui(db,root,source,sku,spec,digest,factory.inspect,factory.privacy_gate))
                self.assertEqual(dest.read_bytes(),candidate)
                dest.write_bytes(b'changed');self.assertEqual(build_apps.ui_revision_receipts(root),[])
                self.assertEqual(source.read_bytes(),original)

    def test_local_webapp_edition_real_http_and_idempotence(self):
        import sqlite3,zipfile,hashlib,build_apps,build_utilities,titan_innovation,titan_design,titan_build
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"discover",return_value=[]):
            root=Path(d)
            with closing(sqlite3.connect(root/"titan-queue.db")) as db:
                key=titan_innovation.intake(db,{"kind":"curated","workflow":"REGISTER-VERSION-CHECK","evidence":"synthetic acceptance"})
                self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],1)
                self.assertTrue(titan_innovation.approve(db,key))
                with patch.dict(build_utilities.PROGRAMS,{},clear=True):
                    titan_design.seed(db)
                    self.assertTrue(titan_build.run(db,root,factory.inspect,factory.privacy_gate)[0]["built"])
                    sku="FLUX-PY-INNOV-"+key.upper()
                    report=build_apps.produce_webapps(db,root,factory.inspect,factory.privacy_gate)
                    self.assertEqual(report["new"],1)
                    self.assertEqual(report["verified_editions"],1)
                    archive=root/"output"/"local-webapps"/(sku+"-WEBAPP-V1.zip")
                    before=hashlib.sha256(archive.read_bytes()).hexdigest()
                    self.assertEqual(build_apps.produce_webapps(db,root,factory.inspect,factory.privacy_gate)["new"],0)
                    self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),before)
                    self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],1)
                    factory.cycle(publish=False)
                    queue=json.loads((root/"qualification-queue.json").read_text())
                    self.assertTrue(any(x["sku"].endswith("-WEBAPP-V1") for x in queue["items"]), [(Path(e["path"]).name,e.get("error")) for e in json.loads((root/"report.json").read_text())["inventory"]])
                    edition=next(x for x in queue["items"] if x["sku"].endswith("-WEBAPP-V1"))
                    self.assertEqual(edition["status"],"webapp_candidate_browser_review_required")
                    self.assertIn("browser_ui_test",edition["pending_checks"])
                    self.assertFalse(edition["sale_enabled"])
                    self.assertEqual(len(edition["evidence"][0]["runtime_checks"]),12)
                    self.assert_private_candidate(edition,archive)
                    self.assertEqual(json.loads((root/"metrics.json").read_text())["webapp_editions"],1)
                    self.assertTrue(any(x["sku"].endswith("-WEBAPP-V1") and x["family"]=="Application" and not x["payment_enabled"] for x in json.loads((root/"public-catalog.json").read_text())["products"]))
                    with zipfile.ZipFile(archive,"a") as z:z.writestr("extra.py","raise RuntimeError('untrusted')")
                    with self.assertRaises(ValueError):build_apps.verify_webapp(archive,sku,build_utilities.PROGRAMS[sku])


    def test_cloud_preflight_uses_external_staging_without_network(self):
        import hashlib,os,zipfile
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            stage=root/"commerce-staging"
            objects=stage/"objects"
            objects.mkdir(parents=True)
            tmp=objects/"fixture.zip"
            with zipfile.ZipFile(tmp,"w") as z:z.writestr("README.txt","synthetic acceptance")
            sha=hashlib.sha256(tmp.read_bytes()).hexdigest()
            tmp.rename(objects/(sha+".zip"))
            sku="FLUX-PY-FIXTURE-001"
            item={"sku":sku,"sha256":sha,"object_key":"objects/"+sha+".zip","status":"staged_exact_zip","sale_enabled":False,"commercial_review_required":True}
            control.atomic_json(stage/"delivery-staging.json",{"schema":1,"items":[item],"commercial_release":False,"payment_activation":False})
            staging={"status":"completed","transfer_manifest_status":"ready","local_staging_root":str(stage)}
            with patch.dict(os.environ,{"FLUX_BLOB_STORE_ID":"","FLUX_BLOB_TRANSFER_TOKEN":""}):
                result=factory.private_cloud_preflight(staging)
            self.assertEqual(result["status"],"awaiting_transfer_approvals",result)
            self.assertEqual(result["counts"],{"awaiting_transfer_approval":1})
            self.assertFalse(result["network_access"])
            self.assertFalse(result["payment_enabled"])
            control.atomic_json(root/"blob-transfer-approvals.json",{"schema":1,"items":[{"sku":sku,"sha256":sha,"cloud_transfer_authorized":True,"privacy_review":True,"ip_disclosure_review":True}]})
            with patch.dict(os.environ,{"FLUX_BLOB_STORE_ID":"","FLUX_BLOB_TRANSFER_TOKEN":""}),patch.object(factory.shutil,"which",return_value="synthetic-node"):
                result=factory.private_cloud_preflight(staging)
            self.assertEqual(result["counts"],{"ready":1})
            self.assertEqual(result["status"],"awaiting_private_store_configuration")
            self.assertNotIn(str(root),json.dumps(result))
            (objects/(sha+".zip")).write_bytes(b"changed")
            self.assertEqual(factory.private_cloud_preflight(staging)["status"],"archive_review_required")


    def test_make_editions_offline_fabrication_and_qualification(self):
        import sqlite3,build_make,build_utilities,titan_design,titan_build,hashlib
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"discover",return_value=[]):
            root=Path(d)
            base,contract=next(iter(build_utilities.RULE_CONTRACTS.items()))
            with closing(sqlite3.connect(root/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{base:build_utilities.PROGRAMS[base]},clear=True):
                titan_design.seed(db)
                self.assertTrue(titan_build.run(db,root,factory.inspect,factory.privacy_gate)[0]["built"])
                report=build_make.produce_rule_editions(db,root,factory.inspect,factory.privacy_gate)
                self.assertEqual(report["new"],1)
                self.assertFalse(report["make_import_verified"])
                path=root/"output"/"make-editions"/(base+"-MAKE-V1.zip")
                before=hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(build_make.produce_rule_editions(db,root,factory.inspect,factory.privacy_gate)["new"],0)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),before)
                factory.cycle(publish=False)
                q=json.loads((root/"qualification-queue.json").read_text())
                item=next(x for x in q["items"] if x["sku"].endswith("-MAKE-V1"))
                self.assertEqual(item["status"],"make_candidate_import_review_required")
                self.assertIn("make_execution_test",item["pending_checks"])
                self.assertFalse(item["sale_enabled"])
                self.assertFalse(item["evidence"][0]["runtime_fixture_passed"])
                self.assert_private_candidate(item,path)
                self.assertEqual(json.loads((root/"metrics.json").read_text())["make_editions"],1)
                self.assertTrue(any(x["sku"].endswith("-MAKE-V1") and x["family"]=="Make" and not x["payment_enabled"] for x in json.loads((root/"public-catalog.json").read_text())["products"]))


    @unittest.skipUnless(__import__('os').name=='nt' and __import__('shutil').which('node'),'Windows and Node private archive runtime')
    def test_makecall2_encrypted_without_transfer_approval(self):
        self._assert_product_ui_revision_encryption('FLUX-PY-BACKUP-AGE-001-MAKE-V1','makecall2')

    def test_make_callable_revision_private_and_exact_contract(self):
        import sqlite3,zipfile,hashlib,copy,random,build_make,build_apps,build_utilities,titan_intelligence,archive_key_windows as keys
        from contextlib import closing
        rng=random.Random(437);count=0
        for base,original_contract in build_utilities.RULE_CONTRACTS.items():
            for op in build_make.RULE_SYMBOLS:
                c=dict(original_contract,operator=op);d=build_make.callable_rule_design(base,c);k,a,b=[c[x] for x in ('identifier','actual','threshold')]
                self.assertFalse(d['autoActivate']);self.assertNotIn('teamId',d)
                for i in range(10000):
                    x,y=rng.randrange(-2,10**12+3),rng.randrange(-2,10**12+3)
                    if i%7==0:x=-1
                    if i%11==0:y=10**12+1
                    if i%13==0:x=y
                    key='' if i%17==0 else 'A'+str(i)
                    value=build_make.simulate_callable_rule(d,{k:key,a:x,b:y})
                    want='invalid_input' if not key or not 0<=x<=10**12 or not 0<=y<=10**12 else 'matched' if titan_intelligence.OPS[op](x,y) else 'no_match'
                    self.assertEqual(value['status'],want);count+=1
                bad=copy.deepcopy(d);bad['modules'][1]['config']['mapper'].pop('status')
                with self.assertRaises(ValueError):build_make.simulate_callable_rule(bad,{k:'T',a:1,b:0})
            old=build_make.rule_edition_members(base,original_contract);revised=build_make.callable_rule_members(base,original_contract)
            self.assertTrue(all(revised[k]==v for k,v in old.items()))
            with tempfile.TemporaryDirectory() as d:
                root=Path(d).resolve();out=root/'output'/'make-editions';out.mkdir(parents=True);source=out/(base+'-MAKE-V1.zip');dest=root/'private-make.zip'
                with zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as z:
                    for n,v in old.items():z.writestr(n,v)
                raw=source.read_bytes();digest=hashlib.sha256(raw).hexdigest()
                with closing(sqlite3.connect(root/'titan-queue.db')) as db,patch.object(build_apps,'ui_revision_path',return_value=dest),patch.object(keys,'private_path',side_effect=lambda p:Path(p).resolve()):
                    prepare=lambda data:build_make.prepare_make_revision(data,base,original_contract,digest,factory.inspect,factory.privacy_gate)
                    self.assertTrue(build_apps.upgrade_ui_artifact(db,root,source,digest,prepare));self.assertEqual(source.read_bytes(),raw)
                    receipt=build_apps.ui_revision_receipts(root);self.assertEqual(len(receipt),1);self.assertEqual(receipt[0][3:5],(4,11))
                    self.assertEqual(build_apps.private_ui_candidates(root)[0][1],'makecall2')
                    self.assertFalse(build_apps.upgrade_ui_artifact(db,root,source,digest,prepare))
                    dest.write_bytes(b'changed');self.assertEqual(build_apps.ui_revision_receipts(root),[])
        self.assertEqual(count,100000)

    @unittest.skipUnless(__import__('shutil').which('node'),'Node needed for local static site safety tests')
    def test_static_site_ui_revision_exact_original_and_csv_safety(self):
        import sqlite3,zipfile,hashlib,build_web,build_apps,build_utilities,archive_key_windows as keys,shutil
        from contextlib import closing
        base='FLUX-PY-BACKUP-AGE-001';contract=dict(build_utilities.RULE_CONTRACTS[base],kind='rule');node=shutil.which('node')
        old=build_web.site_members(base,contract);safe=build_web.safe_site_members(base,contract,old)
        self.assertEqual(old['config.js'],safe['config.js']);self.assertEqual(old['example.csv'],safe['example.csv']);self.assertEqual(build_web.verify_site_safety(safe,node),7)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();out=root/'output'/'static-sites';out.mkdir(parents=True);source=out/(base+'-SITE-V1.zip');dest=root/'private-site.zip'
            with zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as z:
                for name,data in old.items():z.writestr(name,data)
            original=source.read_bytes();digest=hashlib.sha256(original).hexdigest()
            with closing(sqlite3.connect(root/'titan-queue.db')) as db,patch.object(build_apps,'ui_revision_path',return_value=dest),patch.object(keys,'private_path',side_effect=lambda p:Path(p).resolve()):
                prepare=lambda raw:build_web.prepare_site_ui_revision(raw,base,contract,digest,factory.inspect,factory.privacy_gate,node)
                self.assertTrue(build_apps.upgrade_ui_artifact(db,root,source,digest,prepare));self.assertEqual(source.read_bytes(),original)
                receipt=build_apps.ui_revision_receipts(root);self.assertEqual(len(receipt),1);self.assertEqual(receipt[0][3:5],(9,7))
                self.assertEqual(build_apps.private_ui_candidates(root)[0][1],'sitesafe2')
                self.assertFalse(build_apps.upgrade_ui_artifact(db,root,source,digest,prepare));self.assertEqual(source.read_bytes(),original)
                dest.write_bytes(b'changed');self.assertEqual(build_apps.ui_revision_receipts(root),[])

    def test_static_site_editions_offline_fabrication_and_qualification(self):
        import sqlite3,build_web,build_utilities,titan_design,titan_build,hashlib,shutil
        from contextlib import closing
        if not shutil.which("node"):self.skipTest("Node runtime unavailable")
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"discover",return_value=[]):
            root=Path(d)
            base,contract=next(iter(build_utilities.RULE_CONTRACTS.items()))
            with closing(sqlite3.connect(root/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{base:build_utilities.PROGRAMS[base]},clear=True):
                titan_design.seed(db)
                self.assertTrue(titan_build.run(db,root,factory.inspect,factory.privacy_gate)[0]["built"])
                report=build_web.produce_sites(db,root,factory.inspect,factory.privacy_gate)
                self.assertEqual(report["new"],1,report)
                self.assertFalse(report["browser_ui_verified"])
                path=root/"output"/"static-sites"/(base+"-SITE-V1.zip")
                before=hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(build_web.produce_sites(db,root,factory.inspect,factory.privacy_gate)["new"],0)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),before)
                factory.cycle(publish=False)
                q=json.loads((root/"qualification-queue.json").read_text())
                item=next(x for x in q["items"] if x["sku"].endswith("-SITE-V1"))
                self.assertEqual(item["status"],"site_candidate_browser_review_required")
                self.assertIn("browser_ui_test",item["pending_checks"])
                self.assertFalse(item["sale_enabled"])
                self.assertEqual(json.loads((root/"metrics.json").read_text())["static_sites"],1)
                self.assert_private_candidate(item,path)
                self.assertTrue(any(x["sku"].endswith("-SITE-V1") and x["family"]=="Web" and not x["payment_enabled"] for x in json.loads((root/"public-catalog.json").read_text())["products"]))


    @unittest.skipUnless(__import__('shutil').which('node'),'Node needed for existing-format revisions')
    def test_preserved_formats_revised_without_generating_variants(self):
        import sqlite3,zipfile,hashlib,build_apps,build_web,build_utilities,titan_design,titan_build,titan_innovation,archive_key_windows as keys
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();settings=control.defaults()
            with closing(sqlite3.connect(root/'titan-queue.db')) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                key=titan_innovation.intake(db,{"kind":"curated","workflow":"REGISTER-VERSION-CHECK","evidence":"synthetic acceptance"})
                self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],1)
                self.assertTrue(titan_innovation.approve(db,key))
                sku='FLUX-PY-INNOV-'+key.upper()
                base,contract=next(iter(build_utilities.RULE_CONTRACTS.items()))
                contract=dict(contract,kind='rule')
                build_utilities.PROGRAMS[base]=titan_innovation.COMPILERS['rule'](contract)
                titan_design.seed(db)
                results=titan_build.run(db,root,factory.inspect,factory.privacy_gate,limit=2)
                self.assertEqual(sum(bool(x['built']) for x in results),2)
                titan_innovation.load_approved(db,build_utilities.PROGRAMS)
                # First exercise the actual production entry point with no editions:
                # no missing ZIP is created even with an approved source.
                spec=build_utilities.PROGRAMS[sku]
                settings['modules'].update(apps=True,web=True,design_and_build=True)
                with patch.object(factory,'local_revision_runtime',return_value=True),patch.object(build_apps,'ui_revision_path',side_effect=lambda state,edition:root/(edition+'-private-test.zip')),patch.object(keys,'private_path',side_effect=lambda p:Path(p).resolve()):
                    for kind in ('apps','web'):
                        self.assertEqual(factory.revise_preserved_format(db,root,settings,{'prototypes':1},kind)['new'],0)
                    old_app=root/'output'/'local-webapps'/(sku+'-WEBAPP-V1.zip')
                    old_site=root/'output'/'static-sites'/(base+'-SITE-V1.zip')
                    for path,members,table in ((old_app,build_apps.webapp_members(sku,spec),'webapp_editions'),(old_site,build_web.site_members(base,contract),'static_site_editions')):
                        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
                            for name,data in members.items():z.writestr(name,data)
                        db.execute('INSERT INTO '+table+'(sku,digest) VALUES(?,?)',(path.stem,hashlib.sha256(path.read_bytes()).hexdigest()))
                    db.commit();originals={path:path.read_bytes() for path in (old_app,old_site)}
                    self.assertEqual(factory.revise_preserved_format(db,root,settings,{'prototypes':0},'apps')['status'],'preserved_no_automatic_variants')
                    settings['paused']=True
                    self.assertEqual(factory.revise_preserved_format(db,root,settings,{'prototypes':1},'web')['status'],'preserved_no_automatic_variants')
                    settings['paused']=False
                    for kind in ('apps','web'):
                        self.assertEqual(factory.revise_preserved_format(db,root,settings,{'prototypes':1},kind)['new'],0)
                    receipts=build_apps.ui_revision_receipts(root)
                    self.assertEqual({row[0]:row[3:5] for row in receipts},{old_app.stem:(12,7),old_site.stem:(9,7)})
                    for path,data in originals.items():self.assertEqual(path.read_bytes(),data)
                    self.assertEqual(len(list((root/'output'/'local-webapps').glob('*.zip'))),1)
                    self.assertEqual(len(list((root/'output'/'static-sites').glob('*.zip'))),1)
                    for kind in ('apps','web'):
                        self.assertEqual(factory.revise_preserved_format(db,root,settings,{'prototypes':1},kind)['new'],0)
                    self.assertEqual(len(build_apps.ui_revision_receipts(root)),2)
                    self.assertEqual(build_apps.ui_revision_snapshot(root,100)['formats'],[1,1,0])

    @unittest.skipUnless(__import__("os").name=="nt","Native Windows CPU sampler")
    def test_windows_cpu_sampler_native(self):
        fraction=control.windows_cpu_busy()
        self.assertIsNotNone(fraction)
        self.assertGreaterEqual(fraction,0)
        self.assertLessEqual(fraction,1)

    def test_ollama_model_reserve_requires_complete_local_metadata(self):
        import copy
        gib=control.GIB
        tags={"models":[{"name":"qwen3:4b","digest":"a"*64,"size":int(2.4*gib)}]}
        show={"model_info":{"general.architecture":"qwen3","general.parameter_count":4_020_000_000,
             "qwen3.block_count":36,"qwen3.attention.head_count_kv":8,
             "qwen3.attention.key_length":128,"qwen3.attention.value_length":128}}
        empty={"models":[]}
        estimate=control.estimate_ollama_reserve("qwen3:4b",tags,show,empty)
        self.assertEqual(estimate,4*gib)
        larger=copy.deepcopy(tags);larger["models"][0]["size"]=3*gib
        self.assertEqual(control.estimate_ollama_reserve("qwen3:4b",larger,show,empty),6*gib)
        for tag,metadata,ps,model in (
            ({},show,empty,"qwen3:4b"),(tags,{},empty,"qwen3:4b"),
            (tags,show,{"models":[{"name":"anything"}]},"qwen3:4b"),
            (tags,show,empty,"gemma4:26b"),(tags,show,{},"qwen3:4b")):
            self.assertEqual(control.estimate_ollama_reserve(model,tag,metadata,ps),6*gib)
        invalid=copy.deepcopy(show);invalid["model_info"]["qwen3.attention.key_length"]=True
        self.assertEqual(control.estimate_ollama_reserve("qwen3:4b",tags,invalid,empty),6*gib)
        invalid=copy.deepcopy(tags);invalid["models"][0]["digest"]="not-a-digest"
        self.assertEqual(control.estimate_ollama_reserve("qwen3:4b",invalid,show,empty),6*gib)
        c=control.defaults()
        base={"windows":True,"available_memory_bytes":estimate,"cpu_count":8,
              "cpu_busy_fraction":0.30,"load_per_cpu":None,"disk_free_bytes":100*gib}
        self.assertEqual(control.adaptive_budget(c,base)["limits"]["proposals"],0)
        admitted=control.adaptive_budget(c,base,serial_ollama=True,ollama_reserve_bytes=estimate)
        self.assertEqual(admitted["limits"]["proposals"],1)
        self.assertEqual(admitted["ollama_reserve_bytes"],estimate)
        for resources in (dict(base,available_memory_bytes=estimate-1),dict(base,cpu_busy_fraction=0.90),
                          dict(base,available_memory_bytes=3*gib),dict(base,available_memory_bytes=None)):
            self.assertEqual(control.adaptive_budget(c,resources,serial_ollama=True,ollama_reserve_bytes=estimate)["limits"]["proposals"],0)
        self.assertEqual(control.adaptive_budget(c,base,serial_ollama=True,ollama_reserve_bytes=1)["limits"]["proposals"],0)
        self.assertEqual(control.adaptive_budget(c,base,serial_ollama=True,ollama_reserve_bytes=estimate,pending_evaluations=100)["limits"]["proposals"],0)
        c["paused"]=True
        self.assertEqual(control.adaptive_budget(c,base,serial_ollama=True,ollama_reserve_bytes=estimate)["limits"]["proposals"],0)

    def test_console_relief_keeps_logs_and_requests_recheck_only_after_attempt(self):
        import os
        gib=control.GIB
        cfg=control.defaults()
        cfg["ollama"]="on"
        resources={"windows":True,"available_memory_bytes":18*gib//4,"cpu_count":8,
                   "cpu_busy_fraction":0.1,"load_per_cpu":None,"disk_free_bytes":100*gib}
        reserve=21*gib//4
        decision=control.adaptive_budget(cfg,resources,serial_ollama=True,ollama_reserve_bytes=reserve)
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
            state=Path(d)
            control.save(state,cfg)
            log=state/"runner.log";log.write_text("persistent transcript")
            proof=state/"runtime-isolation-status.json"
            proof.write_text(json.dumps({"runner":"flux","parent_runner":"independent_flux_task","t":100}))
            with patch.object(control,"clear_own_console_scrollback",return_value=True) as clear,patch.object(control,"available_memory",side_effect=[18*gib//4,22*gib//4]),patch.object(control.time,"sleep"):
                self.assertTrue(control.relieve_console_memory(state,decision,windows=True,now=100))
                self.assertFalse(control.relieve_console_memory(state,decision,windows=True,now=101))
                clear.assert_called_once()
            result=json.loads((state/"console-scrollback-status.json").read_text())
            self.assertEqual(result["status"],"gain")
            self.assertEqual(result["after"],22*gib//4)
            self.assertEqual(log.read_text(),"persistent transcript")
            self.assertEqual(control.adaptive_budget(cfg,resources,serial_ollama=True,ollama_reserve_bytes=reserve)["limits"]["proposals"],0)
            self.assertEqual(control.adaptive_budget(cfg,dict(resources,available_memory_bytes=result["after"]),serial_ollama=True,ollama_reserve_bytes=reserve)["limits"]["proposals"],1)

    def test_console_relief_never_clears_foreign_pause_or_other_blocker(self):
        import os
        gib=control.GIB
        cfg=control.defaults();cfg["ollama"]="on"
        resources={"windows":True,"available_memory_bytes":18*gib//4,"cpu_count":8,
                   "cpu_busy_fraction":0.1,"load_per_cpu":None,"disk_free_bytes":100*gib}
        reserve=21*gib//4
        decision=control.adaptive_budget(cfg,resources,serial_ollama=True,ollama_reserve_bytes=reserve)
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}),patch.object(control,"clear_own_console_scrollback") as clear:
            state=Path(d);control.save(state,cfg)
            proof=state/"runtime-isolation-status.json"
            proof.write_text(json.dumps({"runner":"flux","parent_runner":"independent_flux_task","t":100}))
            self.assertFalse(control.relieve_console_memory(state,decision,windows=True,now=100)) # no transcript
            (state/"runner.log").write_text("persisted")
            for parent in ("shared_flux_task","LABIEO","RIKO"):
                proof.write_text(json.dumps({"runner":"flux","parent_runner":parent,"t":100}))
                self.assertFalse(control.relieve_console_memory(state,decision,windows=True,now=100))
            proof.write_text(json.dumps({"runner":"flux","parent_runner":"independent_flux_task","t":100}))
            self.assertFalse(control.relieve_console_memory(state,decision,windows=True,now=1901))
            self.assertFalse(control.relieve_console_memory(state,dict(decision,reasons=decision["reasons"]+["evaluation_backpressure"]),windows=True,now=100))
            self.assertFalse(control.relieve_console_memory(state,dict(decision,ollama_reserve_bytes=6*gib),windows=True,now=100))
            cfg["paused"]=True;control.save(state,cfg)
            self.assertFalse(control.relieve_console_memory(state,decision,windows=True,now=100))
            clear.assert_not_called()

    def test_console_relief_stops_permanently_when_no_gain_or_unsupported(self):
        import os
        gib=control.GIB
        cfg=control.defaults();cfg["ollama"]="on"
        resources={"windows":True,"available_memory_bytes":18*gib//4,"cpu_count":8,
                   "cpu_busy_fraction":0.1,"load_per_cpu":None,"disk_free_bytes":100*gib}
        decision=control.adaptive_budget(cfg,resources,serial_ollama=True,ollama_reserve_bytes=21*gib//4)
        for supported in (True,False):
            with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
                state=Path(d);control.save(state,cfg);(state/"runner.log").write_text("persisted")
                proof=state/"runtime-isolation-status.json";proof.write_text(json.dumps({"runner":"flux","parent_runner":"independent_flux_task","t":100}))
                with patch.object(control,"clear_own_console_scrollback",return_value=supported) as clear,patch.object(control,"available_memory",return_value=18*gib//4),patch.object(control.time,"sleep"):
                    self.assertEqual(control.relieve_console_memory(state,decision,windows=True,now=100),supported)
                    proof.write_text(json.dumps({"runner":"flux","parent_runner":"independent_flux_task","t":100000}))
                    self.assertFalse(control.relieve_console_memory(state,decision,windows=True,now=100000))
                    clear.assert_called_once()
                self.assertEqual(json.loads((state/"console-scrollback-status.json").read_text())["status"],"no_gain" if supported else "unsupported")

    def test_windows_resource_safety(self):
        c=control.defaults()
        base={"windows":True,"available_memory_bytes":8*control.GIB,"cpu_count":8,
              "cpu_busy_fraction":0.30,"load_per_cpu":None,"disk_free_bytes":100*control.GIB}
        self.assertAlmostEqual(control.busy_fraction((10,20,30),(30,70,80)),0.8)
        self.assertIsNone(control.busy_fraction((10,20,30),(80,70,80)))
        self.assertIsNone(control.busy_fraction((10,20,30),(10,20,30)))
        self.assertEqual(control.adaptive_budget(c,base)["limits"]["workers"],1)
        self.assertEqual(control.adaptive_budget(c,base)["limits"]["proposals"],1)
        ram_tight=control.adaptive_budget(c,dict(base,available_memory_bytes=4*control.GIB))
        self.assertEqual(ram_tight["limits"]["proposals"],0)
        self.assertGreater(ram_tight["limits"]["batch"],0)
        high=control.adaptive_budget(c,dict(base,cpu_busy_fraction=0.90))
        self.assertEqual(high["limits"]["proposals"],0)
        self.assertEqual(high["limits"]["batch"],5)
        for snapshot in (dict(base,cpu_busy_fraction=0.97),dict(base,cpu_busy_fraction=None),
                         dict(base,available_memory_bytes=2*control.GIB),dict(base,available_memory_bytes=None)):
            self.assertTrue(control.windows_pressure(snapshot))
            self.assertEqual(control.adaptive_budget(c,snapshot)["limits"]["batch"],0)
        self.assertEqual(c,control.defaults())

    def test_integrated_cycle_defers_heavy_stages_on_pressure(self):
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(control,"stage_pressure",return_value="windows_cpu_saturated"),patch.object(factory,"titan_plan") as design,patch.object(factory,"progressive") as production,patch.object(factory,"cycle") as inventory,patch.object(factory,"titan_storage_audit") as storage,patch.object(factory,"commerce_audit") as commerce,patch.object(factory,"sales_preparation") as sale,patch.object(factory,"titan_capacity_audit") as capacity:
            self.assertEqual(factory.integrated_cycle(),0)
            for mock in (design,production,inventory,storage,commerce,sale,capacity):mock.assert_not_called()
            report=json.loads((Path(d)/"integrated-cycle.json").read_text())
            self.assertTrue(all(v["status"]=="paused" and v["reason"]=="windows_cpu_saturated" for v in report["stages"].values()))
            self.assertFalse(control.load(d)["paused"])

    def test_adaptive_limits_never_exceed_operator_configuration(self):
        c=control.defaults()
        c.update(batch=40,workers=3,prototypes=8,proposals=5)
        before=json.dumps(c,sort_keys=True)
        ample={"available_memory_bytes":12*control.GIB,"cpu_count":8,"load_per_cpu":0.1,"disk_free_bytes":100*control.GIB}
        self.assertEqual(control.adaptive_budget(c,ample)["limits"],{k:c[k] for k in control.LIMITS})
        moderate=control.adaptive_budget(c,dict(ample,available_memory_bytes=4*control.GIB))
        self.assertEqual(moderate["limits"],{"batch":10,"workers":2,"prototypes":2,"proposals":1})
        low=control.adaptive_budget(c,dict(ample,available_memory_bytes=2*control.GIB))
        self.assertEqual(low["limits"],{"batch":5,"workers":1,"prototypes":1,"proposals":0})
        critical=control.adaptive_budget(c,dict(ample,available_memory_bytes=control.GIB//2))
        self.assertEqual(critical["limits"]["batch"],0)
        self.assertEqual(critical["limits"]["prototypes"],0)
        self.assertEqual(critical["limits"]["proposals"],0)
        self.assertEqual(control.adaptive_budget(c,ample,pending_evaluations=80)["limits"]["proposals"],0)
        unknown=control.adaptive_budget(c,dict(ample,available_memory_bytes=None))
        self.assertEqual(unknown["limits"]["workers"],1)
        self.assertEqual(unknown["limits"]["proposals"],1)
        self.assertEqual(json.dumps(c,sort_keys=True),before)
        c["modules"]["innovation_evaluation"]=False
        self.assertEqual(control.adaptive_budget(c,ample)["limits"]["proposals"],0)
        c["paused"]=True
        self.assertEqual(control.adaptive_budget(c,ample)["limits"]["batch"],0)
        self.assertEqual(control.adaptive_budget(c,ample)["limits"]["prototypes"],0)

    def test_adaptive_budget_is_applied_to_real_design_dispatch(self):
        import build_utilities,titan_innovation,titan_build,titan_discovery,titan_design,titan_local_design
        import build_apps,build_make,build_web
        from contextlib import ExitStack
        with tempfile.TemporaryDirectory() as d,ExitStack() as stack:
            root=Path(d)
            stack.enter_context(patch.object(factory,"STATE",root))
            stack.enter_context(patch.object(factory,"titan_selftest",return_value=True))
            for name in ("RULE_CONTRACTS","AGGREGATE_CONTRACTS","INTEGRITY_CONTRACTS","ALLOCATION_CONTRACTS","CURATED_WORKFLOW_CONTRACTS"):
                stack.enter_context(patch.object(build_utilities,name,{}))
            stack.enter_context(patch.object(build_utilities,"PROGRAMS",{}))
            stack.enter_context(patch.object(titan_discovery,"discover",return_value={"source_missing":True}))
            stack.enter_context(patch.object(titan_discovery,"discover_occupations",return_value={"source_missing":True}))
            evaluation=stack.enter_context(patch.object(titan_innovation,"evaluate_pending",return_value={"fixture_passed":0,"fixture_failed":0}))
            review=stack.enter_context(patch.object(titan_innovation,"auto_review",return_value={}))
            seed=stack.enter_context(patch.object(titan_design,"seed"))
            build=stack.enter_context(patch.object(titan_build,"run",return_value=[]))
            model=stack.enter_context(patch.object(titan_local_design,"run"))
            webapp=stack.enter_context(patch.object(build_apps,"produce_webapps",return_value={}))
            make=stack.enter_context(patch.object(build_make,"produce_rule_editions",return_value={}))
            web=stack.enter_context(patch.object(build_web,"produce_sites",return_value={}))
            experimental=stack.enter_context(patch.object(titan_build,"run_experimental",return_value={}))
            c=control.defaults()
            c["ollama"]="on"
            control.save(root,c)
            original=(root/"factory-control.json").read_bytes()
            low={"available_memory_bytes":control.GIB//2,"cpu_count":8,"load_per_cpu":0,"disk_free_bytes":100*control.GIB}
            with patch.object(control,"resource_snapshot",return_value=low):
                factory.titan_plan()
            for mock in (evaluation,review,seed,build,model,webapp,make,web,experimental):mock.assert_not_called()
            self.assertIn("critical_memory_pressure",json.loads((root/"resource-status.json").read_text())["reasons"])
            self.assertEqual((root/"factory-control.json").read_bytes(),original)
            ample=dict(low,available_memory_bytes=4*control.GIB)
            with patch.object(control,"resource_snapshot",return_value=ample):
                factory.titan_plan()
            self.assertEqual(evaluation.call_args.kwargs["limit"],10)
            self.assertEqual(build.call_args.kwargs["workers"],2)
            self.assertEqual(build.call_args.kwargs["limit"],10)
            webapp.assert_not_called()
            self.assertEqual(make.call_args.kwargs["limit"],2)
            web.assert_not_called()
            self.assertEqual(experimental.call_args.kwargs["limit"],2)
            self.assertEqual((root/"factory-control.json").read_bytes(),original)
            # Exercise the actual dispatch on a previously discovered need,
            # without a real scheduler or Ollama service on the owner's PC.
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect(root/"titan-queue.db")) as db:
                db.execute("CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY, occupation TEXT, title TEXT, benefit TEXT, source_revision TEXT)")
            model.return_value={"status":"service_deferred","error":"URLError"}
            with patch.object(control,"resource_snapshot",return_value=ample), patch.object(control,"recover_local_ollama",return_value={"status":"start_requested"}) as recover:
                factory.titan_plan()
            recover.assert_called_once()
            plan=json.loads((root/"titan-plan.json").read_text())
            self.assertEqual(plan["local_design"]["status"],"service_deferred")
            self.assertEqual(plan["ollama_recovery"]["status"],"start_requested")
            self.assertEqual((root/"factory-control.json").read_bytes(),original)
            # The actual factory entry point grants a short serial burst and
            # refuses the next request when memory drops below the safe floor.
            def run_serial(*args,**kwargs):
                self.assertEqual(kwargs["limit"],1)
                self.assertFalse(kwargs["warm_model"])
                with patch.object(control,"resource_snapshot",side_effect=[ample,ample,low]):
                    self.assertTrue(kwargs["before_request"]())
                    self.assertFalse(kwargs["before_request"]())
                return {"status":"resource_deferred","proposal_requests":1}
            model.side_effect=run_serial
            with patch.object(control,"resource_snapshot",return_value=ample):
                factory.titan_plan()
            self.assertEqual((root/"factory-control.json").read_bytes(),original)
            # A previously deferred Windows cycle gets first use of RAM before
            # catalogue processing. Later resource pressure cannot prevent that
            # request or cause a second one.
            windows=dict(ample,windows=True,cpu_busy_fraction=0.25,available_memory_bytes=7*control.GIB)
            tight=dict(windows,available_memory_bytes=4*control.GIB)
            order=[]
            first=True
            def snapshot(_):
                return windows if first else tight
            def fake_discover(*args,**kwargs):
                nonlocal first
                order.append("discovery")
                first=False
                return {"source_missing":True}
            def early_model(*args,**kwargs):
                order.append("model")
                self.assertEqual(kwargs["limit"],1)
                self.assertFalse(kwargs["warm_model"])
                self.assertTrue(kwargs["before_request"]())
                self.assertFalse(kwargs["before_request"]())
                return {"proposal_requests":1}
            model.reset_mock()
            model.side_effect=early_model
            with patch.object(control,"resource_snapshot",side_effect=snapshot),patch.object(titan_discovery,"discover",side_effect=fake_discover):
                factory.titan_plan()
            self.assertEqual(order,["model","discovery"])
            model.assert_called_once()
            self.assertEqual((root/"factory-control.json").read_bytes(),original)
            # When neither sampling point has memory, there is no inference.
            previous=json.loads((root/"titan-plan.json").read_text())
            previous["local_design"]={"status":"resource_deferred"}
            (root/"titan-plan.json").write_text(json.dumps(previous))
            model.reset_mock()
            with patch.object(control,"resource_snapshot",return_value=tight):
                factory.titan_plan()
            model.assert_not_called()
            self.assertEqual(json.loads((root/"titan-plan.json").read_text())["local_design"]["status"],"resource_deferred")
            # If RAM becomes available only after discovery, the ordinary
            # inference point still works, with the original full model.
            order.clear()
            first=True
            def late_snapshot(_):
                return tight if first else windows
            with patch.object(control,"resource_snapshot",side_effect=late_snapshot),patch.object(titan_discovery,"discover",side_effect=fake_discover):
                factory.titan_plan()
            self.assertEqual(order,["discovery","model"])
            model.assert_called_once()
            self.assertEqual(model.call_args.kwargs["model"],__import__("os").environ.get("FLUX_LOCAL_MODEL","qwen3:4b"))
            self.assertEqual((root/"factory-control.json").read_bytes(),original)
            # Four GiB is sufficient for the operator-authorized cold Qwen3
            # admission.  A fresh sample below four GiB still refuses it.
            model.reset_mock()
            model.side_effect=early_model
            with patch.object(control,"resource_snapshot",return_value=tight),patch.object(control,"local_ollama_reserve",return_value=4*control.GIB):
                factory.titan_plan()
            model.assert_called_once()
            model.reset_mock()
            with patch.object(control,"resource_snapshot",return_value=dict(tight,available_memory_bytes=4*control.GIB-1)),patch.object(control,"local_ollama_reserve",return_value=4*control.GIB):
                factory.titan_plan()
            model.assert_not_called()
            # Later metadata loss must restore the conservative gate before
            # inference, not reuse an earlier relaxed estimate.
            calibrated=11*control.GIB//2
            mid=dict(windows,available_memory_bytes=calibrated)
            def admitted_model(*args,**kwargs):
                self.assertEqual(kwargs["model"],__import__("os").environ.get("FLUX_LOCAL_MODEL","qwen3:4b"))
                self.assertEqual(kwargs["limit"],1)
                self.assertFalse(kwargs["warm_model"])
                self.assertTrue(kwargs["before_request"]())
                self.assertFalse(kwargs["before_request"]())
                return {"proposal_requests":1}
            model.reset_mock()
            model.side_effect=admitted_model
            with patch.object(control,"resource_snapshot",return_value=mid),patch.object(control,"local_ollama_reserve",return_value=calibrated):
                factory.titan_plan()
            model.assert_called_once()
            self.assertEqual(json.loads((root/"titan-plan.json").read_text())["resource_decisions"]["ollama"]["ollama_reserve_bytes"],calibrated)
            def guard_model(*args,**kwargs):
                self.assertEqual(kwargs["limit"],1)
                self.assertFalse(kwargs["warm_model"])
                self.assertFalse(kwargs["before_request"]())
                return {"status":"resource_deferred","proposal_requests":0}
            model.reset_mock()
            model.side_effect=guard_model
            with patch.object(control,"resource_snapshot",return_value=mid),patch.object(control,"local_ollama_reserve",side_effect=[calibrated,6*control.GIB]):
                factory.titan_plan()
            model.assert_called_once()
            self.assertEqual((root/"factory-control.json").read_bytes(),original)
            # Relief is not permission to infer: only a fresh safe sample is.
            for recovered in (False,True):
                previous=json.loads((root/"titan-plan.json").read_text())
                previous["local_design"]={"status":"resource_deferred"}
                (root/"titan-plan.json").write_text(json.dumps(previous))
                model.reset_mock()
                model.side_effect=admitted_model
                relieved=False
                def refreshed(_):
                    return mid if relieved and recovered else tight
                def relief(*args,**kwargs):
                    nonlocal relieved
                    relieved=True
                    return True
                with patch.object(control,"resource_snapshot",side_effect=refreshed),patch.object(control,"relieve_console_memory",side_effect=relief) as attempt,patch.object(control,"local_ollama_reserve",return_value=calibrated):
                    factory.titan_plan()
                self.assertGreaterEqual(attempt.call_count,1)
                self.assertEqual(model.call_count,int(recovered))
                self.assertEqual((root/"factory-control.json").read_bytes(),original)


    def test_fixture_http_retry_only_for_transient_windows_disconnect(self):
        import build_apps,urllib.error,io
        from unittest.mock import Mock,MagicMock
        error=OSError("synthetic loopback connection aborted");error.winerror=10053
        response=MagicMock();response.__enter__.return_value.status=200;response.__enter__.return_value.read.return_value=b"actual result"
        opener=Mock();opener.open.side_effect=[urllib.error.URLError(error),response]
        args=("http://127.0.0.1:12345/run",b"fixture",{})
        self.assertEqual(build_apps.fixture_http_request(opener,*args),(200,b"actual result"))
        self.assertEqual(opener.open.call_count,2)
        opener.reset_mock();opener.open.side_effect=error
        with self.assertRaises(OSError):build_apps.fixture_http_request(opener,*args)
        self.assertEqual(opener.open.call_count,2)
        opener.reset_mock();opener.open.side_effect=urllib.error.HTTPError(args[0],403,"denied",{},io.BytesIO(b"denied"))
        self.assertEqual(build_apps.fixture_http_request(opener,*args),(403,b"denied"))
        self.assertEqual(opener.open.call_count,1)
        opener.reset_mock();opener.open.side_effect=OSError("unexpected")
        with self.assertRaises(OSError):build_apps.fixture_http_request(opener,*args)
        self.assertEqual(opener.open.call_count,1)

    def test_analysis_application_two_views_and_stale_certificate(self):
        import sqlite3,zipfile,hashlib,build_apps,build_utilities,titan_innovation,titan_design,titan_build
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d,patch.object(factory,"STATE",Path(d)),patch.object(factory,"discover",return_value=[]):
            root=Path(d)
            with closing(sqlite3.connect(root/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
                key=titan_innovation.intake(db,{"kind":"group_formula","expression":["a","b","mul","1","add"],"reduction":"sum","evidence":"synthetic acceptance"})
                self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],1)
                self.assertTrue(titan_innovation.approve(db,key))
                titan_design.seed(db)
                self.assertTrue(titan_build.run(db,root,factory.inspect,factory.privacy_gate)[0]["built"])
                sku="FLUX-PY-INNOV-"+key.upper()
                report=build_apps.produce_webapps(db,root,factory.inspect,factory.privacy_gate,limit=1)
                self.assertEqual(report["new"],1)
                self.assertEqual(report["verified_analysis_editions"],1)
                archive=root/"output"/"local-webapps"/(sku+"-ANALYSIS-V1.zip")
                before=hashlib.sha256(archive.read_bytes()).hexdigest()
                report=build_apps.produce_webapps(db,root,factory.inspect,factory.privacy_gate,limit=2)
                self.assertEqual(report["new"],1) # Only the existing-style web edition is new.
                self.assertEqual(report["verified_analysis_editions"],1)
                self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),before)
                self.assertEqual(build_apps.produce_webapps(db,root,factory.inspect,factory.privacy_gate)["new"],0)
                # The two local HTTP editions are qualified in parallel.
                # Avoid runpy's process-global mutation in worker threads.
                with patch("runpy.run_path",side_effect=AssertionError("unsafe threaded execution")):
                    factory.cycle(publish=False)
                q=json.loads((root/"qualification-queue.json").read_text())
                self.assertTrue(any(x["sku"].endswith("-ANALYSIS-V1") for x in q["items"]), [(Path(e["path"]).name,e.get("error")) for e in json.loads((root/"report.json").read_text())["inventory"]])
                item=next(x for x in q["items"] if x["sku"].endswith("-ANALYSIS-V1"))
                self.assertEqual(item["status"],"analysis_app_candidate_browser_review_required")
                self.assertIn("browser_ui_test",item["pending_checks"])
                self.assertFalse(item["sale_enabled"])
                self.assertIn("independent_detail_output",item["evidence"][0]["runtime_checks"])
                self.assert_private_candidate(item,archive)
                self.assertEqual(json.loads((root/"metrics.json").read_text())["analysis_apps"],1)
                self.assertTrue(any(x["sku"].endswith("-ANALYSIS-V1") and x["family"]=="Application" and not x["payment_enabled"] for x in json.loads((root/"public-catalog.json").read_text())["products"]))
                with db:db.execute("UPDATE capability_reviews SET code_sha256='stale' WHERE id=?",(key,))
                factory.cycle(publish=False)
                q=json.loads((root/"qualification-queue.json").read_text())
                item=next(x for x in q["items"] if x["sku"].endswith("-ANALYSIS-V1"))
                self.assertNotEqual(item["status"],"analysis_app_candidate_browser_review_required")
                self.assertEqual(json.loads((root/"metrics.json").read_text())["analysis_apps"],0)
                self.assertFalse(any(x["sku"]==sku for x in json.loads((root/"public-catalog.json").read_text())["products"]))
                self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),before)


    def test_v64_normal_stock_preset_and_serial_budget(self):
        c=control.defaults()
        self.assertEqual({k:c[k] for k in control.LIMITS},{"batch":20,"workers":3,"prototypes":5,"proposals":2})
        old=dict(c,**control.LEGACY_LIMITS);old.pop('capacity_revision');old['paused']=True;old['modules']['publication']=False
        upgraded=control.validate(old)
        self.assertTrue(upgraded['paused']);self.assertFalse(upgraded['modules']['publication'])
        self.assertEqual(upgraded['proposals'],2)
        previous=dict(c,capacity_revision=1,batch=50,workers=3,prototypes=10,proposals=5)
        self.assertEqual(control.validate(previous)['proposals'],2)
        old['proposals']=1
        self.assertEqual(control.validate(old)['proposals'],1)
        manual=dict(c,proposals=2,batch=10)
        self.assertEqual(control.validate(manual)['proposals'],2)
        ample={"available_memory_bytes":12*control.GIB,"cpu_count":8,"load_per_cpu":0.1,"disk_free_bytes":100*control.GIB}
        moderate=dict(ample,available_memory_bytes=4*control.GIB)
        self.assertEqual(control.adaptive_budget(c,moderate,serial_ollama=True)['limits']['proposals'],1)
        self.assertEqual(control.adaptive_budget(c,moderate)['limits']['proposals'],1)
        self.assertEqual(control.adaptive_budget(manual,moderate,serial_ollama=True)['limits']['proposals'],1)
        for snapshot in (dict(moderate,available_memory_bytes=2*control.GIB),dict(moderate,disk_free_bytes=1),):
            self.assertEqual(control.adaptive_budget(c,snapshot,serial_ollama=True)['limits']['proposals'],0)
        self.assertEqual(control.adaptive_budget(c,dict(moderate,load_per_cpu=1.1),serial_ollama=True)['limits']['proposals'],1)
        self.assertEqual(control.adaptive_budget(c,dict(moderate,available_memory_bytes=None),serial_ollama=True)['limits']['proposals'],1)
        self.assertEqual(control.adaptive_budget(c,ample,pending_evaluations=100,serial_ollama=True)['limits']['proposals'],0)

class ArchiveCacheIdentityTests(unittest.TestCase):
    def test_equal_size_mtime_rewrite_never_reuses_old_qualification(self):
        import os,hashlib,sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();out=state/'output';out.mkdir();path=out/'FLUX-PY-SYNTHETIC.zip';path.write_bytes(b'AAAA');st=path.stat()
            with closing(sqlite3.connect(state/'factory.db')) as db:
                db.execute('create table quality_cache(path text primary key,size integer,mtime_ns integer,policy text)');db.commit()
            def qual(p):return {'status':'functional_candidate_business_review_required','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'runtime_fixture_passed':True,'documentation':True}
            with patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]),patch.object(factory,'quality',side_effect=qual) as quality:
                factory.cycle(publish=False);a=json.loads((state/'public-catalog.json').read_text())['products'][0]['sha256']
                factory.cycle(publish=False);self.assertEqual(quality.call_count,1)
                path.write_bytes(b'BBBB');os.utime(path,ns=(st.st_atime_ns,st.st_mtime_ns))
                self.assertEqual((path.stat().st_size,path.stat().st_mtime_ns),(st.st_size,st.st_mtime_ns))
                factory.cycle(publish=False);b=json.loads((state/'public-catalog.json').read_text())['products'][0]['sha256'];self.assertNotEqual(a,b);self.assertEqual(b,hashlib.sha256(path.read_bytes()).hexdigest());self.assertEqual(quality.call_count,2)
                factory.cycle(publish=False);self.assertEqual(quality.call_count,2)
                with patch.object(factory,'archive_identity',side_effect=OSError('synthetic identity outage')):
                    factory.cycle(publish=False);self.assertEqual(json.loads((state/'public-catalog.json').read_text())['products'],[])
                self.assertEqual(path.read_bytes(),b'BBBB')
            with closing(sqlite3.connect(state/'factory.db')) as db:self.assertIn('identity',{r[1] for r in db.execute('pragma table_info(quality_cache)')})

    @unittest.skipUnless(__import__('os').name=='nt','Windows change-time fallback')
    def test_windows_missing_change_time_falls_back_to_digest(self):
        import hashlib,os
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()/'fixture.zip';path.write_bytes(b'AAAA');st=path.stat()
            with patch.object(factory,'windows_change_time',return_value=None):
                before=factory.archive_identity(path);self.assertEqual(before[-2:],('digest',hashlib.sha256(b'AAAA').hexdigest()))
                path.write_bytes(b'BBBB');os.utime(path,ns=(st.st_atime_ns,st.st_mtime_ns))
                after=factory.archive_identity(path);self.assertEqual(after[-2:],('digest',hashlib.sha256(b'BBBB').hexdigest()));self.assertNotEqual(before,after)

    def test_exact_zip_changed_comment_and_corruption_with_restored_mtime(self):
        import os,hashlib,zipfile,build_utilities
        with tempfile.TemporaryDirectory() as d:
            state=Path(d).resolve();out=state/'output'/'utilities';out.mkdir(parents=True)
            sku='FLUX-PY-CACHE-FIXTURE';spec=build_utilities.CURATED_WORKFLOWS['ECOM-PROMOTION-MARGIN'];path=out/(sku+'.zip')
            with patch.dict(build_utilities.PROGRAMS,{sku:spec},clear=True),patch.object(factory,'STATE',state),patch.object(factory,'discover',return_value=[]):
                build_utilities.build_one(out,sku,spec)
                with zipfile.ZipFile(path,'a') as z:z.comment=b'AAAA'
                st=path.stat();factory.cycle(publish=False);a=json.loads((state/'public-catalog.json').read_text())['products'][0]
                self.assertEqual(a['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
                with zipfile.ZipFile(path,'a') as z:z.comment=b'BBBB'
                os.utime(path,ns=(st.st_atime_ns,st.st_mtime_ns));self.assertEqual((path.stat().st_size,path.stat().st_mtime_ns),(st.st_size,st.st_mtime_ns))
                factory.cycle(publish=False);b=json.loads((state/'public-catalog.json').read_text())['products'][0];self.assertNotEqual(a['sha256'],b['sha256']);self.assertEqual(b['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
                raw=path.read_bytes();offset=raw.rfind(b'PK\x05\x06');self.assertGreaterEqual(offset,0);path.write_bytes(raw[:offset]+b'BAD!'+raw[offset+4:]);os.utime(path,ns=(st.st_atime_ns,st.st_mtime_ns))
                factory.cycle(publish=False);self.assertEqual(json.loads((state/'public-catalog.json').read_text())['products'],[]);self.assertEqual(path.stat().st_size,st.st_size)

