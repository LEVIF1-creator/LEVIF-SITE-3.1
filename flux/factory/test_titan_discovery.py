import json,sqlite3,tempfile,unittest
from pathlib import Path
from titan_discovery import discover,classify

class DiscoveryTests(unittest.TestCase):
    def test_incremental_discovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"flux/metiers/systems.json"
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps({"A":[{"title":"Doublons","benefit":"Détecter les doublons"},{"title":"Échéance","benefit":"Contrôler le retard"}]}),encoding="utf8")
            db=sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            self.assertEqual(discover(db,root,1)["processed"],1)
            self.assertEqual(discover(db,root,1)["processed"],2)
            self.assertEqual(discover(db,root,1)["new_candidates"],0)
            self.assertEqual(classify(db),{"deduplication":1,"deadline":1})
            self.assertEqual(classify(db),{})
            self.assertEqual(db.execute("SELECT count(*) FROM discovery_triage WHERE state='schema_required'").fetchone()[0],2)

    def test_routes_many_needs_to_one_real_contract_and_resumes(self):
        from titan_discovery import route_contracts
        from titan_innovation import evaluate_pending,auto_review,load_approved
        from build_utilities import CURATED_WORKFLOW_CONTRACTS
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"flux/metiers/systems.json"
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps({"A":[{"title":"Version de registre différente","benefit":"Comparer les versions"}],
                "B":[{"title":"Autre révision de dossier","benefit":"Comparer les révisions"},
                     {"title":"Sans rapport","benefit":"Aucun traitement défini"}]}),encoding="utf8")
            db=sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            discover(db,root)
            self.assertEqual(route_contracts(db,limit=1)["processed"],1)
            route_contracts(db)
            self.assertEqual(route_contracts(db)["processed"],0)
            self.assertEqual(db.execute("SELECT count(*) FROM discovery_contract_links").fetchone()[0],2)
            self.assertEqual(db.execute("SELECT count(*) FROM innovation_needs").fetchone()[0],1)
            self.assertEqual(evaluate_pending(db,root)["fixture_passed"],1)
            self.assertEqual(auto_review(db,{},{},curated_workflows=CURATED_WORKFLOW_CONTRACTS)["approved"],1)
            programs={}
            self.assertEqual(load_approved(db,programs),1)
            self.assertEqual(load_approved(db,programs),0)

    def test_routing_is_conservative(self):
        from titan_discovery import route_title
        self.assertIsNone(route_title("Inventaire incomplet","Comparer le nombre de fiches"))
        self.assertIsNone(route_title("Risque technique","Calculer une décision de sécurité"))
        self.assertEqual(route_title("Dossier clos sans bordereau","Contrôler la référence"),"CONDITIONAL-TRACE-CHECK")


    def test_coverage_counts_needs_not_contracts(self):
        from titan_discovery import design_coverage
        import titan_innovation
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE discovery_needs(id TEXT PRIMARY KEY)")
        db.executemany("INSERT INTO discovery_needs VALUES(?)",[(x,) for x in ("a","b","c","d","e")])
        db.commit()
        for index,(status,needs) in enumerate([("design_approved",("a","b")),("fixture_failed",("b","c")),("business_review_pending",("d",))]):
            key=titan_innovation.intake(db,dict(kind="rule",identifier="record"+str(index),actual="units",threshold="limit",operator="gt",evidence="synthetic"))
            with db:
                db.execute("UPDATE innovation_needs SET status=? WHERE id=?",(status,key))
                db.executemany("INSERT INTO discovery_contract_links VALUES(?,?)",[(need,key) for need in needs])
        report=design_coverage(db)
        self.assertEqual(report["indexed_needs"],5)
        self.assertEqual(report["unresolved_needs"],3)
        self.assertEqual(report["counts"],{"technically_covered":2,"evaluation_pending":0,"prototype_review":1,"failed_only":1,"no_linked_contract":1})


    def test_occupation_context_ingestion_resume_and_source_counts(self):
        from titan_discovery import discover_occupations,design_source_counts
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"flux/metiers/lots.json"
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps([[["A","Logistique","Stocks et inventaires."],["B","Achat","Réceptions et confirmations."]]]),encoding="utf8")
            db=sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            self.assertEqual(discover_occupations(db,root,1)["new_candidates"],1)
            self.assertEqual(discover_occupations(db,root,1)["new_candidates"],1)
            self.assertEqual(discover_occupations(db,root,1)["new_candidates"],0)
            self.assertEqual(design_source_counts(db),{"occupation_contexts":2,"other_catalogue_descriptions":0})
            self.assertEqual(db.execute("SELECT occupation,benefit FROM discovery_needs ORDER BY occupation").fetchall(),
                [("A","Stocks et inventaires."),("B","Réceptions et confirmations.")])
            source.write_text(json.dumps([[["B","Achat","Réceptions et confirmations."],["A","Logistique","Stocks et inventaires."]]]),encoding="utf8")
            self.assertEqual(discover_occupations(db,root)["new_candidates"],0)
            self.assertEqual(db.execute("SELECT count(*) FROM discovery_needs").fetchone()[0],2)

    def test_exact_profession_routes_reopen_without_generic_rescan_and_build(self):
        import hashlib,build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts
        from unittest.mock import patch
        from contextlib import closing
        entries=[["D1438","Commande payée non préparée","Paiement confirmé, préparation non commencée et délai franchi.","ECOM-PAID-ORDER-PREPARATION"],["D1438","Contrôle du total de panier","Somme articles + port + taxes moins remise comparée au total source.","ECOM-BASKET-LINE-RECONCILIATION"],["D1438","Stock réellement disponible","Stock physique hors réserves et allocations inférieur à l’affichage public.","ECOM-SELLABLE-STOCK-RECONCILIATION"],["N1209","Seuils reappro","Lors de la revue stock : consommation, délai, tampon, disponible, arrivages à temps, multiple.","LOGISTICS-NET-REPLENISHMENT"]]
        jobs={}
        for job,title,benefit,workflow in entries:
            jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        # Identical words in a different profession do not invent a new system.
        jobs["OTHER"]=[jobs["D1438"][0]]
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d).resolve()/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d).resolve()
            source=root/"flux/metiers/systems.json"
            source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],5)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,1,NULL FROM discovery_needs")
            db.commit()
            first=route_contracts(db,limit=1)
            self.assertEqual(first["new_contracts"],1)
            self.assertEqual(first["remaining"],3)
            self.assertEqual(route_contracts(db)["new_contracts"],3)
            self.assertEqual(route_contracts(db)["processed"],0)
            self.assertEqual(db.execute("SELECT count(*) FROM discovery_contract_links").fetchone()[0],4)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],4)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],4)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),4);self.assertTrue(all(x["built"] for x in batch))
            proof=titan_innovation.metrics(db,root,build_utilities.PROGRAMS)
            self.assertEqual(proof["manufactured_products"],4)
            self.assertEqual(proof["manufactured_occupation_coverage"],{"occupations":2,"occupations_with_multiple_distinct":1,"max_distinct_for_one_occupation":3})
            import zipfile
            paths=list((root/"output"/"utilities").glob("*.zip"))
            self.assertEqual(len(paths),4)
            self.assertEqual(len({hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}),4)
            for path in paths:
                with zipfile.ZipFile(path) as archive:
                    self.assertIn("GUIDE-FR.txt",archive.namelist())
            from titan_discovery import public_specific_occupations
            codes=public_specific_occupations(db)
            self.assertEqual(sorted(x[0] for x in codes.values()),["D1438","D1438","D1438","N1209"])
            with patch.object(factory,"STATE",root),patch.object(factory,"discover",return_value=[]):
                factory.cycle(publish=False)
            feed=json.loads((root/"public-catalog.json").read_text(encoding="utf8"))["products"]
            self.assertEqual(len(feed),4)
            self.assertEqual(sorted(p["occupation_codes"][0] for p in feed),["D1438","D1438","D1438","N1209"])
            self.assertTrue(all(p["status"]=="fixture_tested" and p["payment_enabled"] is False for p in feed))
            titan_design.seed(db)
            self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])

    def test_new_exact_profession_needs_are_built_and_not_counted_twice(self):
        import build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts,SPECIFIC_NEEDS,public_specific_occupations
        from unittest.mock import patch
        from contextlib import closing
        names={"LOGISTICS-DOCK-OVERLAP","LOGISTICS-OTIF-BY-CARRIER","ECOM-REFUND-REVIEW"}
        jobs={}
        for job,title,benefit,workflow in SPECIFIC_NEEDS:
            if workflow in names:jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d)/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d);source=root/"flux/metiers/systems.json";source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],3)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,1,NULL FROM discovery_needs");db.commit()
            self.assertEqual(route_contracts(db)["new_contracts"],3)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],3)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],3)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),3);self.assertTrue(all(x["built"] for x in batch))
            self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],3)
            self.assertEqual(sorted(v[0] for v in public_specific_occupations(db).values()),["D1438","N1209","N1209"])
            self.assertEqual(route_contracts(db)["new_contracts"],0)
            titan_design.seed(db);self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])

    def test_v58_exact_needs_restart_and_occupation_links(self):
        import build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts,SPECIFIC_NEEDS,public_specific_occupations
        from unittest.mock import patch
        from contextlib import closing
        names={"LOGISTICS-ASN-SCAN-RECONCILIATION","ECOM-CONVERSION-DROP"}
        jobs={}
        for job,title,benefit,workflow in SPECIFIC_NEEDS:
            if workflow in names:jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d)/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d);source=root/"flux/metiers/systems.json";source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],2)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,3,NULL FROM discovery_needs");db.commit()
            self.assertEqual(route_contracts(db)["new_contracts"],2)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],2)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],2)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),2);self.assertTrue(all(x["built"] for x in batch))
            self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],2)
            self.assertEqual(sorted(v[0] for v in public_specific_occupations(db).values()),["D1438","N1209"])
            self.assertEqual(route_contracts(db)["new_contracts"],0)
            titan_design.seed(db);self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])

    def test_v61_exact_needs_restart_and_occupation_links(self):
        import build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts,SPECIFIC_NEEDS,public_specific_occupations
        from unittest.mock import patch
        from contextlib import closing
        names={"LOGISTICS-DORMANT-STOCK","ECOM-DELIVERY-PROMISE-RISK","ECOM-RETURN-REASON-RATE","ECOM-PROMOTION-MARGIN"}
        jobs={}
        for job,title,benefit,workflow in SPECIFIC_NEEDS:
            if workflow in names:jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d)/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d);source=root/"flux/metiers/systems.json";source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],4)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,4,NULL FROM discovery_needs");db.commit()
            self.assertEqual(route_contracts(db)["new_contracts"],4)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],4)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],4)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),4);self.assertTrue(all(x["built"] for x in batch))
            self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],4)
            self.assertEqual(sorted(v[0] for v in public_specific_occupations(db).values()),["D1438","D1438","D1438","N1209"])
            self.assertEqual(route_contracts(db)["new_contracts"],0)
            titan_design.seed(db);self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])

    def test_v62_exact_needs_restart_and_occupation_links(self):
        import build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts,SPECIFIC_NEEDS,public_specific_occupations
        from unittest.mock import patch
        from contextlib import closing
        names={"TRANSLATION-PLACEHOLDER-PARITY","TRANSLATION-NUMBER-PARITY","TRANSLATION-REPETITION-CONSISTENCY","RETAIL-COMPARABLE-WEEKDAY-MEDIAN"}
        jobs={}
        for job,title,benefit,workflow in SPECIFIC_NEEDS:
            if workflow in names:jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d)/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d);source=root/"flux/metiers/systems.json";source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],4)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,5,NULL FROM discovery_needs");db.commit()
            self.assertEqual(route_contracts(db)["new_contracts"],4)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],4)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],4)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),4);self.assertTrue(all(x["built"] for x in batch))
            self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],4)
            self.assertEqual(sorted(v[0] for v in public_specific_occupations(db).values()),["D1502","E1120","E1120","E1120"])
            self.assertEqual(set(titan_innovation.public_titles(db).values()),{build_utilities.PROFESSION_WORKFLOW_GUIDES[n][0] for n in names})
            self.assertEqual(route_contracts(db)["new_contracts"],0)
            titan_design.seed(db);self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])

    def test_v67_exact_needs_restart_and_occupation_links(self):
        import build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts,SPECIFIC_NEEDS,public_specific_occupations
        from unittest.mock import patch
        from contextlib import closing
        names={"TRANSLATION-REVERSE-WORKDAY-SCHEDULE","RETAIL-SHELF-FACING-CAPACITY","LOGISTICS-PICK-WAVE-CAPACITY"}
        jobs={}
        for job,title,benefit,workflow in SPECIFIC_NEEDS:
            if workflow in names:jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d)/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d);source=root/"flux/metiers/systems.json";source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],3)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,6,NULL FROM discovery_needs");db.commit()
            self.assertEqual(route_contracts(db)["new_contracts"],3)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],3)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],3)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),3);self.assertTrue(all(x["built"] for x in batch))
            self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],3)
            self.assertEqual(sorted(v[0] for v in public_specific_occupations(db).values()),["D1502","E1120","N1209"])
            self.assertEqual(set(titan_innovation.public_titles(db).values()),{build_utilities.PROFESSION_WORKFLOW_GUIDES[n][0] for n in names})
            self.assertEqual(route_contracts(db)["new_contracts"],0)
            titan_design.seed(db);self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])

    def test_v78_exact_needs_restart_and_occupation_links(self):
        import build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts,SPECIFIC_NEEDS,public_specific_occupations
        from unittest.mock import patch
        from contextlib import closing
        names={"SALES-SECTOR-PORTFOLIO-ALLOCATION","SERVICE-CABIN-BUFFER-AUDIT","SALES-FOLLOWUP-DRAFT-SCHEDULE"}
        jobs={}
        for job,title,benefit,workflow in SPECIFIC_NEEDS:
            if workflow in names:jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d)/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d);source=root/"flux/metiers/systems.json";source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],3)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,8,NULL FROM discovery_needs");db.commit()
            self.assertEqual(route_contracts(db)["new_contracts"],3)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],3)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],3)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),3);self.assertTrue(all(x["built"] for x in batch))
            self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],3)
            self.assertEqual(sorted(v[0] for v in public_specific_occupations(db).values()),["D1225","D1401","D1401"])
            self.assertEqual(set(titan_innovation.public_titles(db).values()),{build_utilities.PROFESSION_WORKFLOW_GUIDES[n][0] for n in names})
            self.assertEqual(route_contracts(db)["new_contracts"],0)
            titan_design.seed(db);self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])

    def test_v68_exact_needs_restart_and_occupation_links(self):
        import build_utilities,titan_innovation,titan_design,titan_build,factory
        from titan_discovery import route_contracts,SPECIFIC_NEEDS,public_specific_occupations
        from unittest.mock import patch
        from contextlib import closing
        names={"PRINT-EFFECTIVE-IMAGE-DENSITY","SALES-QUOTE-LINE-VERSION-DIFF","SERVICE-WAITLIST-SLOT-MATCH"}
        jobs={}
        for job,title,benefit,workflow in SPECIFIC_NEEDS:
            if workflow in names:jobs.setdefault(job,[]).append({"title":title,"benefit":benefit})
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(Path(d)/"titan-queue.db")) as db,patch.dict(build_utilities.PROGRAMS,{},clear=True):
            root=Path(d);source=root/"flux/metiers/systems.json";source.parent.mkdir(parents=True)
            source.write_text(json.dumps(jobs,ensure_ascii=False),encoding="utf8")
            self.assertEqual(discover(db,root)["new_candidates"],3)
            db.execute("CREATE TABLE discovery_routes(need_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,workflow TEXT)")
            db.execute("INSERT INTO discovery_routes SELECT id,7,NULL FROM discovery_needs");db.commit()
            self.assertEqual(route_contracts(db)["new_contracts"],3)
            self.assertEqual(titan_innovation.evaluate_pending(db,root)["fixture_passed"],3)
            self.assertEqual(titan_innovation.auto_review(db,{},{},curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)["approved"],3)
            titan_design.seed(db)
            batch=titan_build.run(db,root,factory.inspect,factory.privacy_gate)
            self.assertEqual(len(batch),3);self.assertTrue(all(x["built"] for x in batch))
            self.assertEqual(titan_innovation.metrics(db,root,build_utilities.PROGRAMS)["manufactured_products"],3)
            self.assertEqual(sorted(v[0] for v in public_specific_occupations(db).values()),["D1225","D1401","E1308"])
            self.assertEqual(set(titan_innovation.public_titles(db).values()),{build_utilities.PROFESSION_WORKFLOW_GUIDES[n][0] for n in names})
            self.assertEqual(route_contracts(db)["new_contracts"],0)
            titan_design.seed(db);self.assertEqual(titan_build.run(db,root,factory.inspect,factory.privacy_gate),[])
