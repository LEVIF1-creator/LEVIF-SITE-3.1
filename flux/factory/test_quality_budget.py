import hashlib,json,sqlite3,tempfile,unittest,os
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import factory
import factory_control as control


class QualityBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.out=self.root/'output'
        self.out.mkdir()
        self.resources={"available_memory_bytes":12*control.GIB,"cpu_count":4,
                        "load_per_cpu":0.0,"disk_free_bytes":10*control.GIB,"windows":False,"cpu_busy_fraction":None}
        self.calls=[]
        def quality(p):
            self.calls.append(p.name)
            return {"status":"functional_candidate_business_review_required",
                    "sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"runtime_fixture_passed":True,
                    "documentation":True}
        for patcher in (patch.object(factory,"STATE",self.root),
                        patch.object(factory,"discover",return_value=[]),
                        patch.object(factory,"quality",side_effect=quality),
                        patch.object(control,"resource_snapshot",return_value=self.resources),
                        patch.object(control,"stage_pressure",return_value=None),
                        patch("pilot_qualification.qualify_one_product")):
            patcher.start();self.addCleanup(patcher.stop)
        self.configure(20)

    def configure(self,batch,workers=1):
        control.save(self.root,{**control.defaults(),"batch":batch,"workers":workers})

    def add(self,name,folder=None):
        target=folder or self.out
        target.mkdir(parents=True,exist_ok=True)
        p=target/("FLUX-PY-"+name+".zip");p.write_bytes(name.encode())
        return p

    def stale(self):
        with closing(sqlite3.connect(self.root/"factory.db")) as db, db:
            db.execute("UPDATE quality_cache SET policy='obsolete'")
        self.calls.clear()

    def report(self):
        return json.loads((self.root/"report.json").read_text())

    def feed(self):
        return json.loads((self.root/"public-catalog.json").read_text())

    def test_priority_and_no_history_starvation_even_budget_one(self):
        old=[self.add("OLD-"+str(i)) for i in range(5)]
        factory.cycle(publish=False)
        previous=self.feed()
        self.stale()
        new=[self.add("NEW-"+str(i)) for i in range(5)]
        self.configure(1)
        for i in range(4):
            factory.cycle(publish=False)
            self.assertEqual(self.report()["qualification"]["attempted"],1)
            self.assertEqual(len(self.calls),i+1)
        self.assertTrue(all("NEW-" in name for name in self.calls[:3]))
        self.assertIn("OLD-",self.calls[3])
        self.assertEqual(len(self.feed()["products"]),4)
        self.assertEqual(self.report()["qualification"]["pending_review"],4)
        self.assertEqual(len(factory.merge_public_feed(previous,self.feed())[0]["products"]),8)
        # All underlying ZIPs and all historical records are retained.
        self.assertTrue(all(p.exists() for p in old+new))
        with closing(sqlite3.connect(self.root/"factory.db")) as db, db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM inventory").fetchone()[0],8)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM inventory WHERE report LIKE '%runtime_fixture_passed%'").fetchone()[0],8)

    def test_pause_between_waves_never_submits_remaining_or_reuses_stale(self):
        self.add("OLD");factory.cycle(publish=False);self.stale()
        self.add("NEW-1");self.add("NEW-2")
        with patch.object(control,"stage_pressure",side_effect=[None,"windows_cpu_saturated"]):
            factory.cycle(publish=False)
        self.assertEqual(len(self.calls),1)
        report=self.report()
        self.assertEqual(report["qualification"]["stop_reason"],"windows_cpu_saturated")
        self.assertEqual(report["qualification"]["attempted"],1)
        self.assertEqual(sum(r["status"]=="qualification_deferred" for r in report["inventory"]),2)
        self.assertEqual(len(self.feed()["products"]),1)
        self.assertNotIn("FLUX-PY-OLD",{r["sku"] for r in self.feed()["products"]})

    def test_critical_resource_pressure_skips_work_and_keeps_remote_additive(self):
        p=self.add("OLD");factory.cycle(publish=False);previous=self.feed();self.stale()
        with patch.object(control,"resource_snapshot",return_value={**self.resources,"available_memory_bytes":512*1024**2}):
            factory.cycle(publish=False)
        self.assertEqual(self.calls,[])
        self.assertEqual(self.feed()["products"],[])
        self.assertEqual(self.report()["qualification"]["pending_review"],1)
        self.assertEqual(factory.merge_public_feed(previous,self.feed())[0]["products"],previous["products"])
        self.assertTrue(p.exists())

    def test_worker_limit_and_variant_wait_blocks_current_sku(self):
        p=self.add("VARIANT")
        factory.cycle(publish=False);self.calls.clear()
        q=self.add("VARIANT",self.out/"alternate");q.write_bytes(b"other variant")
        self.add("FIRST")
        # Give FIRST precedence over alternate by mtime; VARIANT's new version
        # must block publication of the still-cached old version.
        os.utime(q,ns=(q.stat().st_atime_ns,q.stat().st_mtime_ns+2_000_000_000))
        self.configure(1,workers=3)
        factory.cycle(publish=False)
        self.assertEqual(self.calls,["FLUX-PY-FIRST.zip"])
        self.assertEqual({r["sku"] for r in self.feed()["products"]},{"FLUX-PY-FIRST"})
        factory.cycle(publish=False)
        records=json.loads((self.root/"catalog-candidates.json").read_text())["products"]
        self.assertEqual(next(r for r in records if r["sku"]==p.stem)["status"],"version_conflict")
        self.assertNotIn(p.stem,{r["sku"] for r in self.feed()["products"]})


if __name__=="__main__":unittest.main()
