import json,sqlite3,tempfile,threading,unittest,zlib
from pathlib import Path
from unittest.mock import patch
import factory_control as control
import remote_diagnostics as diag
import titan_queue

class ProductionResourceTests(unittest.TestCase):
    def test_queue_census_matches_claim_and_does_not_change_rows(self):
        db=sqlite3.connect(":memory:")
        titan_queue.init(db)
        now=1000
        specs=[('a','utility','pending',0,0,0),('b','standalone_app','pending',0,0,0),
               ('c','utility','pending',0,0,2000),('d','utility','running',1,999,0),
               ('e','utility','running',1,2000,0),('f','utility','review',5,0,0)]
        for key,generator,state,attempts,lease,retry in specs:
            db.execute("INSERT INTO titan_tasks(id,spec,state,attempts,lease_until,retry_after) VALUES(?,?,?,?,?,?)",
                       (key,json.dumps({"generator":generator}),state,attempts,lease,retry))
        db.commit()
        before=db.execute("SELECT * FROM titan_tasks ORDER BY id").fetchall()
        counts=titan_queue.due_counts(db,('standalone_app',),now)
        self.assertEqual(counts,{"due":3,"claimable":2,"retry_wait":1,"review":1,"running":1,"sampled":False})
        self.assertEqual(before,db.execute("SELECT * FROM titan_tasks ORDER BY id").fetchall())
        with patch.object(titan_queue.time,'time',return_value=now):
            rows=titan_queue.claim(db,limit=10,exclude_generators=('standalone_app',))
        self.assertEqual({r['id'] for r in rows},{'a','d'})
    def test_queue_census_flags_saturated_state(self):
        db=sqlite3.connect(":memory:")
        titan_queue.init(db)
        db.executemany("INSERT INTO titan_tasks(id,spec,retry_after) VALUES(?,?,?)",
                       [(str(i),'{"generator":"utility"}',2000) for i in range(1200)])
        self.assertTrue(titan_queue.due_counts(db,now=1000)["sampled"])
        self.assertEqual(titan_queue.due_counts(db,now=1000)["retry_wait"],1000)
    def test_sampler_does_not_swallow_http_error(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            sampled=threading.Event()
            owner=threading.current_thread()
            main_samples=iter([5*control.GIB,4*control.GIB])
            def memory():
                if threading.current_thread() is owner:return next(main_samples)
                sampled.set()
                return 3*control.GIB
            with patch.object(control,'available_memory',side_effect=memory):
                with self.assertRaisesRegex(OSError,"example"):
                    with control.observe_ollama_request(root)():
                        self.assertTrue(sampled.wait(5))
                        raise OSError("example")
            raw=json.loads((root/"ollama-memory-observation.json").read_text())
            self.assertEqual(raw["status"],"interrupted")
            self.assertGreaterEqual(raw["samples"],1)
            self.assertEqual(raw["minimum"],3*control.GIB)
            self.assertEqual(raw["after"],4*control.GIB)
    def test_private_envelope_validates_and_stays_within_rsa_limit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"titan-plan.json").write_text(json.dumps({"generated_at":999,"resource_decisions":{"queue_and_build":{"reasons":list(diag.POWER_REASONS)+["PRIVATE"]}},"approved_queue_diagnostic":dict(stop="no_claim",batch=10,workers=1,due=1000,claimable=0,retry_wait=1000,review=1000,running=2,attempted=0,built=0,sampled=True,secret="PRIVATE")}))
            (root/"ollama-memory-observation.json").write_text(json.dumps(dict(updated_at=999,status="returned",before=5*control.GIB,minimum=2*control.GIB,after=4*control.GIB,samples=723,elapsed_seconds=181,prompt="PRIVATE")))
            proof=diag.production_resource_snapshot(root,1000)
            self.assertEqual(proof["queue"],["no_claim",10,1,1000,0,1000,1000,2,0,0,(1<<len(diag.POWER_REASONS))-1,1,True])
            self.assertEqual(proof["memory"],["returned",20,8,16,723,181,1])
            self.assertNotIn("PRIVATE",json.dumps(proof))
            self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(",",":")).encode(),9)),446)
            with patch.object(diag,"encrypt",side_effect=lambda p:{"schema":1,"ciphertext":p["kind"] if "kind" in p else "health"}),patch.object(diag,"publish") as pub,patch.object(diag.time,"time",return_value=1000):
                self.assertTrue(diag.tick(root,"token"))
                self.assertEqual(pub.call_args.args[0]["production_resource"]["ciphertext"],"production_resource")

    def test_last_outcome_survives_deferred_cycles_and_is_private(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(control.time,"time",return_value=1000):
                control.remember_ollama_outcome(root,1,{"proposal_requests":1,"proposal_no_fit":1,"review_requests":0,"prompt":"PRIVATE"})
                control.remember_ollama_outcome(root,0,{"status":"resource_deferred"})
            proof=diag.production_resource_snapshot(root,1001)
            self.assertEqual(proof["outcome"],["completed",1,0,1,None,None,None,None,1,None,None,None,None,1])
            self.assertNotIn("PRIVATE",json.dumps(proof))
            self.assertIn("outcome",diag.production_resource_snapshot(root,2000))

    def test_later_metadata_observes_first_and_first_empty_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            receipt=root/"ollama-memory-observation.json"
            receipt.write_text(json.dumps({"updated_at":1000,"status":"returned","before":5*control.GIB,"minimum":2*control.GIB,"after":3*control.GIB}))
            with patch.object(control.time,"time",return_value=1003),patch.object(control,"available_memory",return_value=3*control.GIB):
                control.record_ollama_post_request(root,{"models":[{"name":"PRIVATE"}]})
            with patch.object(control.time,"time",return_value=1010),patch.object(control,"available_memory",return_value=5*control.GIB):
                control.record_ollama_post_request(root,{"models":[]})
            with patch.object(control.time,"time",return_value=1019),patch.object(control,"available_memory",side_effect=AssertionError("not repeated")):
                control.record_ollama_post_request(root,{"models":[]})
            proof=diag.production_resource_snapshot(root,1020)
            self.assertEqual(proof["recovery"],[[False,12,3],[True,20,10]])
            self.assertNotIn("PRIVATE",json.dumps(proof))
            self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(",",":")).encode(),9)),446)
            receipt.write_text(json.dumps({"updated_at":1020,"status":"returned"}))
            self.assertNotIn("recovery",diag.production_resource_snapshot(root,1021))

    def test_recovery_is_observational_only_and_stale_or_invalid_is_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"ollama-memory-observation.json").write_text(json.dumps({"updated_at":1000,"status":"interrupted"}))
            with patch.object(control.time,"time",return_value=100000),patch.object(control,"available_memory",side_effect=AssertionError("stale")):
                control.record_ollama_post_request(root,{"models":[]})
                control.record_ollama_post_request(root,{"models":None})
            self.assertFalse((root/"ollama-post-request.json").exists())

    def test_combined_max_payload_with_last_result_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"titan-plan.json").write_text(json.dumps({"generated_at":999,"resource_decisions":{"queue_and_build":{"reasons":list(diag.POWER_REASONS)}},"approved_queue_diagnostic":dict(stop="no_claim",batch=50,workers=3,due=1000,claimable=1000,retry_wait=1000,review=1000,running=1000,attempted=1000,built=1000,sampled=True)}))
            (root/"ollama-memory-observation.json").write_text(json.dumps(dict(updated_at=998,status="returned",before=16*control.GIB,minimum=2*control.GIB,after=4*control.GIB,samples=723,elapsed_seconds=181)))
            (root/"ollama-post-request.json").write_text(json.dumps(dict(request_at=998,first={"t":999,"empty":False,"available":5*control.GIB},empty={"t":1000,"empty":True,"available":5*control.GIB})))
            with patch.object(control.time,"time",return_value=999):
                control.remember_ollama_outcome(root,10,dict(status="service_deferred",**{k:1000-i for i,k in enumerate(control.OLLAMA_OUTCOME_COUNTS)}))
            proof=diag.production_resource_snapshot(root,1001)
            self.assertTrue({"queue","memory","outcome","recovery"}<=set(proof))
            self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(",",":")).encode(),9)),446)
