import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
import factory_control as control
import factory

class ControlTests(unittest.TestCase):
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
