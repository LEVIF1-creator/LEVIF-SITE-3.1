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
