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
