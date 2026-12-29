import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zlib

import remote_diagnostics as d

class DiagnosticsTests(unittest.TestCase):
    def test_strict_snapshot_only(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            for name,value in {
                "integrated-cycle.json":{"updated_at":100,"current_stage":"design_and_build","phase":"running","pid":77,"stages":{"design_and_build":{"status":"failed","error":"TimeoutExpired","secret":"not-public"}}},
                "design-status.json":{"updated_at":99,"step":"ollama","file":"C:\\private"},
                "titan-plan.json":{"generated_at":99,"local_design":{"status":"service_deferred","accepted":2,"prompt":"PRIVATE TOKEN"}},
                "throughput-status.json":{"updated_at":100,"counters":{"unique_skus":400,"manufactured_products":26},"delta":{"manufactured_products":0},"cycles_without_growth":102,"reasons":["resource_moderate_memory_pressure","secret text"]},
                "publication-status.json":{"updated_at":99,"status":"deferred","error":"URLError","token":"PRIVATE TOKEN"},
                "sales-status.json":{"updated_at":100,"status":"awaiting_private_commerce_storage","cloud_preflight":{"status":"awaiting_transfer_approvals","node_available":False},"path":"C:\\private"}
            }.items():
                (state/name).write_text(json.dumps(value),encoding="utf8")
            report=d.snapshot(state,now=101)
            self.assertEqual(report["step"],"ollama")
            self.assertEqual(report["counts"][0],400)
            self.assertEqual(report["ollama"],"service_deferred")
            self.assertEqual(report["pub_error"],"URLError")
            self.assertEqual(report["stages"][0],["failed","TimeoutExpired"])
            self.assertEqual(report["reasons"],["resource_moderate_memory_pressure"])
            self.assertFalse(report["node"])
            raw=json.dumps(report)
            for secret in ("PRIVATE","private","secret","pid","token","prompt"):
                if secret=="private": continue # fixed commerce status contains private
                self.assertNotIn(secret,raw)
            self.assertLessEqual(len(zlib.compress(json.dumps(report,separators=(",",":")).encode(),9)),446)
    def test_cutover_reason_is_fixed_enum(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            path=state/"python-launcher-cutover.json"
            for value in ("deferred_task_state","deferred_task_owner","deferred_task_action","deferred_task_script","deferred_watchdog_lookup","deferred_watchdog_action","deferred_watchdog_command","deferred_watchdog_schedule","deferred_watchdog_helper","deferred_watchdog_readback"):
                path.write_text(json.dumps({"status":value}))
                self.assertEqual(d.snapshot(state)["python_launcher_cutover"],value)
            path.write_text(json.dumps({"status":"unreviewed raw path or secret"}))
            self.assertIsNone(d.snapshot(state)["python_launcher_cutover"])
    def test_proposal_counts_are_bounded_no_raw_prompt(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            (state/"titan-plan.json").write_text(json.dumps({"local_design":{"review_candidates":2,"proposal_candidates":3,"proposal_requests":1,"proposal_rejected":1,"review_pending":0,"proposal_no_fit":0,"proposal_invalid":1,"proposal_seen":0,"prompt":"PRIVATE"}}))
            self.assertEqual(d.snapshot(state)["proposal"],[2,3,1,1,0,0,1,0])
    def test_cumulative_review_history_is_bounded_and_encrypted(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            (state/"titan-plan.json").write_text(json.dumps({"generated_at":999,"local_design":{"review_history":{"statuses":{"pending":1,"accept":2,"reject":3,"rejected":4,"PRIVATE":123},"reasons":{"fit":2,"unsupported_assumptions":3,"secret":99},"pending_due":1}}}))
            proof=d.design_review_snapshot(state,1000)
            self.assertEqual(proof["statuses"],[1,2,3,4])
            self.assertEqual(proof["reasons"],[2,0,0,0,3,0,0,0])
            self.assertNotIn("PRIVATE",json.dumps(proof))
            self.assertNotIn("secret",json.dumps(proof))
            with patch.object(d,"encrypt",side_effect=[{"schema":1,"ciphertext":"health"},{"schema":1,"ciphertext":"review"}]) as enc,patch.object(d,"publish") as pub,patch.object(d.time,"time",return_value=1000):
                self.assertTrue(d.tick(state,"token"))
                self.assertEqual(pub.call_args.args[0]["design_review"]["ciphertext"],"review")
                self.assertEqual(enc.call_args_list[-1].args[0],proof)
    def test_recent_review_matrix_only_numeric_and_bounded(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root);matrix=[[2,1,0,0],[0,2,3,0],[0,0,0,0],[1,1,1,0],[0,3,2,0],[0,0,0,1]]
            path=state/"titan-plan.json"
            for value in (matrix,[[33,0,0,0]]*6,[[True,0,0,0]]*6,[["PRIVATE",0,0,0]]*6):
                path.write_text(json.dumps({"generated_at":999,"local_design":{"review_history":{"statuses":{},"reasons":{},"pending_due":0},"review_kind_recent":value}}))
                proof=d.design_review_snapshot(state,1000)
                if value==matrix:
                    self.assertEqual(proof["recent_kind_matrix"],matrix)
                    self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(",",":")).encode(),9)),446)
                else:self.assertNotIn("recent_kind_matrix",proof)
                self.assertNotIn("PRIVATE",json.dumps(proof))

    def test_capability_gap_counts_are_private_bounded_and_exact(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root);path=state/"titan-plan.json"
            def report(backlog):
                path.write_text(json.dumps({"generated_at":999,"local_design":{"review_history":{"statuses":{},"reasons":{},"pending_due":0},"capability_gap_backlog":backlog,"raw":"PRIVATE"}}))
                return d.design_review_snapshot(state,1000)
            valid={"advisory_only":True,"unresolved":7,"gaps":{"optimization":4,"interactive_application":2,"unspecified":1}}
            proof=report(valid)
            self.assertEqual(proof["gap_counts"],[0,0,0,4,0,0,0,2,0,0,0,1])
            self.assertNotIn("PRIVATE",json.dumps(proof))
            with patch.object(d,"encrypt",side_effect=[{"schema":1,"ciphertext":"health"},{"schema":1,"ciphertext":"review"}]) as enc,patch.object(d,"publish") as pub,patch.object(d.time,"time",return_value=1000):
                self.assertTrue(d.tick(state,"token"));self.assertEqual(enc.call_args_list[-1].args[0],proof)
                self.assertEqual(pub.call_args.args[0]["design_review"]["ciphertext"],"review")
            for bad in (dict(valid,unresolved=6),dict(valid,advisory_only=False),dict(valid,gaps={"PRIVATE":7}),dict(valid,gaps={"optimization":True}),dict(valid,gaps={"optimization":-1}),dict(valid,gaps={"optimization":10**10})):
                invalid=report(bad);self.assertNotIn("gap_counts",invalid);self.assertNotIn("PRIVATE",json.dumps(invalid))
            counts={k:83333333 for k in d.GAP_ORDER}
            extreme=report(dict(valid,gaps=counts,unresolved=sum(counts.values())))
            self.assertEqual(len(extreme["gap_counts"]),12)
            self.assertLessEqual(len(zlib.compress(json.dumps(extreme,separators=(",",":")).encode(),9)),446)

    def test_catalogue_gap_indices_are_exact_private_read_only_and_rotating(self):
        import hashlib,sqlite3,contextlib
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"flux"/"metiers";source.mkdir(parents=True)
            state=root/"data";state.mkdir()
            systems={"JOB":[{"title":f"Calculation {i}","benefit":f"Public operation {i}"} for i in range(120)]}
            lots=[[['JOB','Profession','Declared public activities']]]
            sysraw=json.dumps(systems).encode();lotraw=json.dumps(lots).encode()
            (source/"systems.json").write_bytes(sysraw);(source/"lots.json").write_bytes(lotraw)
            rev=hashlib.sha256(sysraw).hexdigest();lotrev=hashlib.sha256(lotraw).hexdigest()
            def key(occupation,title,benefit):return hashlib.sha256(json.dumps([occupation,title,benefit],ensure_ascii=False).encode()).hexdigest()
            with contextlib.closing(sqlite3.connect(state/"titan-queue.db")) as db:
                db.executescript("""CREATE TABLE discovery_needs(id TEXT,source_revision TEXT);
                    CREATE TABLE local_design_attempts(need_id TEXT,status TEXT,design_revision INTEGER);
                    CREATE TABLE local_design_gaps(need_id TEXT,design_revision INTEGER,gap TEXT);
                    CREATE TABLE discovery_contract_links(need_id TEXT,contract_id TEXT);
                    CREATE TABLE innovation_needs(id TEXT,status TEXT);""")
                def put(k,r,gap,status="no_fit"):
                    db.execute("INSERT INTO discovery_needs VALUES(?,?)",(k,r));db.execute("INSERT INTO local_design_attempts VALUES(?,?,1)",(k,status))
                    if gap is not None:db.execute("INSERT INTO local_design_gaps VALUES(?,1,?)",(k,gap))
                ids=[key("JOB",v["title"],v["benefit"]) for v in systems["JOB"]]
                for i,k in enumerate(ids):put(k,rev,"numeric_operation" if i<106 else None)
                lotid=key('JOB','Activités métier — Profession','Declared public activities');put(lotid,lotrev,"missing_data_contract")
                put("PRIVATE",rev,"numeric_operation")
                put("different-source",'x'*64,"numeric_operation")
                db.execute("INSERT INTO discovery_contract_links VALUES(?,?)",(ids[5],"accepted"));db.execute("INSERT INTO innovation_needs VALUES('accepted','design_approved')")
                db.commit()
            saved=(state/"titan-queue.db").read_bytes();all_indices=set()
            for i in range(3):
                report=d.catalogue_gap_snapshots(state,900*(100+i),root)
                numeric=report["numeric_operation"]
                self.assertEqual(numeric["matched"],105);self.assertEqual(numeric["source_revision"],rev)
                self.assertEqual(numeric["source"],0);self.assertLessEqual(len(numeric["indices"]),48)
                self.assertFalse(all_indices.intersection(numeric["indices"]));all_indices.update(numeric["indices"])
                self.assertEqual(report["unspecified"]["indices"],list(range(106,120)))
                self.assertEqual(report["missing_data_contract"]["indices"],[0]);self.assertEqual(report["missing_data_contract"]["source"],1)
                self.assertNotIn("PRIVATE",json.dumps(report));self.assertNotIn("Public operation",json.dumps(report))
                for proof in report.values():self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(",",":")).encode(),9)),446)
            self.assertEqual(all_indices,set(range(106))-{5});self.assertEqual((state/"titan-queue.db").read_bytes(),saved)
            proof=d.catalogue_gap_snapshots(state,90000,root)["numeric_operation"]
            with patch.object(d,"catalogue_gap_snapshots",return_value={"numeric_operation":proof}),patch.object(d,"encrypt",side_effect=lambda value:{"schema":1,"ciphertext":"encrypted"}) as enc,patch.object(d,"publish") as pub,patch.object(d.time,"time",return_value=90000):
                self.assertTrue(d.tick(state,"token"));self.assertEqual(pub.call_count,1)
                self.assertEqual(pub.call_args.args[0]["catalogue_gap_numeric_operation"],{"schema":1,"ciphertext":"encrypted"})
                self.assertTrue(any(x.args[0]==proof for x in enc.call_args_list))
            (source/"systems.json").write_bytes(sysraw+b' ')
            self.assertNotIn("numeric_operation",d.catalogue_gap_snapshots(state,90000,root))

    def test_design_failure_survives_missing_or_stale_plan(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            (state/"integrated-cycle.json").write_text(json.dumps({"updated_at":1000,"stages":{
                "design_and_build":{"status":"failed","error":"OperationalError","details":"PRIVATE PATH"}}}))
            (state/"design-status.json").write_text(json.dumps({"step":"experimental","raw":"PRIVATE"}))
            proof=d.design_review_snapshot(state,1001)
            self.assertEqual(proof["design_stage"],["failed","OperationalError"])
            self.assertEqual(proof["design_step"],"experimental")
            self.assertEqual(proof["cycle_age"],1)
            self.assertNotIn("statuses",proof)
            self.assertNotIn("PRIVATE",json.dumps(proof))
            (state/"titan-plan.json").write_text(json.dumps({"generated_at":700,"local_design":{"review_history":{
                "statuses":{"reject":36},"reasons":{"need_mismatch":10},"pending_due":0}}}))
            proof=d.design_review_snapshot(state,1001)
            self.assertEqual(proof["statuses"],[0,0,36,0])
            self.assertEqual(proof["plan_age"],301)
            self.assertEqual(proof["design_stage"],["failed","OperationalError"])
            self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(",",":")).encode(),9)),446)
    def test_rate_limit_and_retry(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            envelope={"schema":1,"ciphertext":"fake"}
            with patch.object(d,"encrypt",return_value=envelope) as enc, patch.object(d,"publish") as pub, patch.object(d.time,"time",return_value=1000):
                self.assertTrue(d.tick(state,"token"))
                self.assertFalse(d.tick(state,"token"))
                pub.assert_called_once_with(envelope,"token")
                enc.assert_called_once()
            with patch.object(d,"encrypt",side_effect=ValueError("fail")),patch.object(d,"publish") as pub,patch.object(d.time,"time",return_value=2000):
                self.assertFalse(d.tick(state,"token"))
                pub.assert_not_called()
            self.assertEqual(d.read(state,"remote-diagnostics-status.json")["status"],"deferred")
            with patch.object(d,"encrypt") as enc,patch.object(d.time,"time",return_value=2100):
                self.assertFalse(d.tick(state,"token"))
                enc.assert_not_called()
    def test_optional_stress_receipt_encrypted_and_never_public_plaintext(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            stress={"v":1,"kind":"product_stress","t":1000,"revision":1,"passed":1,"windows":1,"failed":0,"expected":53,"rows":40000,"results":20000,"max_ms":752,"last":["basket","a"*64,40000,20000,752,6,True]}
            self.assertLessEqual(len(zlib.compress(json.dumps(stress,separators=(',',':')).encode(),9)),446)
            with patch("pilot_qualification.product_stress_snapshot",return_value=stress),patch.object(d,"encrypt",side_effect=[{"schema":1,"ciphertext":"health"},{"schema":1,"ciphertext":"stress"}]) as enc,patch.object(d,"publish") as pub,patch.object(d.time,"time",return_value=1000):
                self.assertTrue(d.tick(state,"token"))
                envelope=pub.call_args.args[0]
                self.assertEqual(envelope["product_stress"]["ciphertext"],"stress")
                self.assertEqual(enc.call_args_list[-1].args[0],stress)
                self.assertNotIn("basket",json.dumps(envelope))
                self.assertNotIn("40000",json.dumps(envelope))

    def test_json_prototype_receipt_encrypted_and_separate(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            proof={'v':1,'kind':'heritage_json_prototypes','t':1000,'passed':1,'expected':70,'review':0,'receipt':['FLUX-LOT-EXAMPLE','a'*64,'b'*64,8,123]}
            self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
            with patch('heritage_baseline.prototype_snapshot',return_value=proof),patch.object(d,'encrypt',side_effect=[{'schema':1,'ciphertext':'health'},{'schema':1,'ciphertext':'prototype'}]) as enc,patch.object(d,'publish') as pub,patch.object(d.time,'time',return_value=1000):
                self.assertTrue(d.tick(state,'token'))
                envelope=pub.call_args.args[0]
                self.assertEqual(envelope['heritage_json_prototypes']['ciphertext'],'prototype')
                self.assertEqual(enc.call_args_list[-1].args[0],proof)
                self.assertNotIn('FLUX-LOT-EXAMPLE',json.dumps(envelope))

    def test_optional_isolation_proof_never_serializes_raw_path(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            fake={"v":1,"kind":"runtime_isolation","t":1000,"runner":"system","cockpit":["labieo"],"enrollment":[],"shortcut":"labieo","shortcut_workdir":"labieo","shortcut_flux":True,"parent_runner":"shared_flux_task","cockpit_refresh":"replaced_old_cockpit","labieo_periodic_checked":True,"labieo_15m_tasks":1,"labieo_15m_recent":True,"labieo_15m_install":True,"terminal_default":"unknown","repair":"repaired"}
            with patch.object(d,"isolation_ready_for_state",return_value=True),patch("factory_desktop.runtime_isolation_check",return_value=fake),patch.object(d,"encrypt",side_effect=[{"schema":1,"ciphertext":"health"},{"schema":1,"ciphertext":"isolation"}]) as enc,patch.object(d,"publish") as pub,patch.object(d.time,"time",return_value=1000):
                self.assertTrue(d.tick(state,"token"))
                self.assertEqual(pub.call_args.args[0]["isolation"]["ciphertext"],"isolation")
                self.assertEqual(enc.call_args_list[-1].args[0],fake)
    def test_destination_fixed_and_no_plaintext(self):
        class FakeReply:
            def __init__(self,value): self.value=value
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def read(self,n): return json.dumps(self.value).encode()
        calls=[]
        class FakeOpener:
            def open(self,req,timeout):
                calls.append(req)
                if len(calls)==1: return FakeReply({"path":"heartbeat.json","sha":"a"*40})
                return FakeReply({"content":{"sha":"b"*40}})
        with patch.object(d.urllib.request,"build_opener",return_value=FakeOpener()):
            d.publish({"schema":1,"ciphertext":"test"},"token")
        self.assertEqual(calls[0].full_url,d.URL+"?ref="+d.BRANCH)
        body=json.loads(calls[1].data)
        self.assertEqual(body["branch"],"flux-titan-diagnostics")
        self.assertEqual(json.loads(base64.b64decode(body["content"])),{"schema":1,"ciphertext":"test"})
        self.assertNotIn("token",json.dumps(body))

    def test_full_encrypted_receipt_response_not_truncated(self):
        # 15 encrypted optional proof groups plus the main report match the
        # physically observed envelope. GitHub adds base64 line breaks and
        # metadata on both the GET and the PUT acknowledgement.
        import textwrap
        encrypted={"schema":1,"cipher":"RSA-OAEP-SHA256+zlib","ciphertext":"A"*684}
        groups=("pilot","product_quality","product_quality_next","product_quality_new_third",
                "heritage_recipient","heritage_status","heritage_quality","heritage_baseline","heritage_json_prototypes",
                "heritage_extended","legacy_titan_qualification","metier_deep_qualification",
                "heritage_failure_diagnostics","isolation","design_review")
        envelope=dict(encrypted,**{name:encrypted for name in groups})
        content="\n".join(textwrap.wrap(base64.b64encode(json.dumps(envelope,separators=(",",":")).encode()).decode(),60))+"\n"
        meta={"path":"heartbeat.json","name":"heartbeat.json","sha":"a"*40,
              "content":content,"encoding":"base64","type":"file",
              "url":d.URL+"?ref="+d.BRANCH,"html_url":"https://github.com/LEVIF1-creator/LEVIF-SITE-3.1/blob/"+d.BRANCH+"/heartbeat.json",
              "git_url":"https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/git/blobs/"+"a"*40,
              "download_url":"https://raw.githubusercontent.com/LEVIF1-creator/LEVIF-SITE-3.1/"+d.BRANCH+"/heartbeat.json",
              "_links":{"self":d.URL,"git":"https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/git/blobs/"+"a"*40,"html":"https://github.com/LEVIF1-creator/LEVIF-SITE-3.1/blob/"+d.BRANCH+"/heartbeat.json"}}
        ack={"content":dict(meta,sha="b"*40),"commit":{"sha":"c"*40,"message":"FLUX: encrypted health report"}}
        get_bytes=json.dumps(meta).encode();put_bytes=json.dumps(ack).encode()
        for body in (get_bytes,put_bytes):
            self.assertGreater(len(body),16384)
            with self.assertRaises(json.JSONDecodeError):json.loads(body[:16384])
        class Reply:
            def __init__(self,body):self.body=body
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,n):return self.body[:n]
        calls=[]
        class Opener:
            def open(self,req,timeout):
                calls.append(req);return Reply(get_bytes if len(calls)==1 else put_bytes)
        with patch.object(d.urllib.request,"build_opener",return_value=Opener()):
            d.publish(envelope,"token")
        self.assertEqual(len(calls),2)
        self.assertEqual(json.loads(base64.b64decode(json.loads(calls[1].data)["content"])),envelope)
        calls.clear()
        class Oversize:
            def open(self,req,timeout):
                calls.append(req);return Reply(b" "*(d.MAX_GITHUB_RESPONSE+1))
        with patch.object(d.urllib.request,"build_opener",return_value=Oversize()):
            with self.assertRaisesRegex(ValueError,"health response limit"):d.publish(envelope,"token")
        self.assertEqual(len(calls),1)

    @unittest.skipUnless(os.name=="nt" and shutil.which("node"),"Windows CNG interoperability")
    def test_actual_windows_encryption_node_decryption(self):
        with tempfile.TemporaryDirectory() as root:
            key=Path(root)/"test.pem"
            js="const c=require('crypto'),fs=require('fs');const k=c.generateKeyPairSync('rsa',{modulusLength:4096});fs.writeFileSync(process.argv[1],k.privateKey.export({format:'pem',type:'pkcs8'}));console.log(JSON.stringify(k.publicKey.export({format:'jwk'})))"
            jwk=json.loads(subprocess.check_output(["node","-e",js,str(key)]))
            def normal(s): return base64.b64encode(base64.urlsafe_b64decode(s+"="*((-len(s))%4))).decode()
            payload={"v":1,"phase":"running","counts":[400,26],"t":12345}
            with patch.object(d,"MODULUS",normal(jwk["n"])),patch.object(d,"EXPONENT",normal(jwk["e"])):
                envelope=d.encrypt(payload)
            dec="const c=require('crypto'),fs=require('fs');process.stdout.write(c.privateDecrypt({key:fs.readFileSync(process.argv[1]),oaepHash:'sha256',padding:c.constants.RSA_PKCS1_OAEP_PADDING},Buffer.from(process.argv[2],'base64')))"
            plaintext=subprocess.check_output(["node","-e",dec,str(key),envelope["ciphertext"]])
            self.assertEqual(json.loads(zlib.decompress(plaintext)),payload)




    def test_v63_power_receipt_bounded_without_machine_details(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            (state/'titan-plan.json').write_text(json.dumps({'generated_at':99,'resource_decisions':{'ollama':{'configured_limits':{'batch':50,'workers':3,'prototypes':10,'proposals':5},'limits':{'batch':10,'workers':2,'prototypes':2,'proposals':3},'resources':{'available_memory_bytes':4*1024**3,'secret':'PRIVATE'}}},'local_design':{'review_history':{'statuses':{},'reasons':{},'pending_due':0},'proposal_requests':2,'review_requests':1}}))
            proof=d.design_review_snapshot(state,100)
            self.assertEqual(proof['power'],[50,3,10,5,10,2,2,3,2]);self.assertEqual(proof['power_requests'],[2,1])
            self.assertNotIn('PRIVATE',json.dumps(proof));self.assertNotIn('available_memory_bytes',json.dumps(proof));self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)

    def test_resource_deferred_receipt_without_review_history(self):
        with tempfile.TemporaryDirectory() as root:
            state=Path(root)
            plan={'generated_at':99,'resource_decisions':{'ollama':{'configured_limits':{'batch':20,'workers':3,'prototypes':5,'proposals':2},'limits':{'batch':10,'workers':1,'prototypes':2,'proposals':0},'resources':{'available_memory_bytes':4*1024**3,'secret':'PRIVATE'},'reasons':['windows_ollama_memory_reserve','moderate_memory_pressure','PRIVATE']}},'local_design':{'status':'resource_deferred'}}
            (state/'titan-plan.json').write_text(json.dumps(plan))
            proof=d.design_review_snapshot(state,100)
            self.assertEqual(proof['power'],[20,3,5,2,10,1,2,0,2])
            self.assertEqual(proof['power_reason_mask'],(1<<9)|(1<<3))
            self.assertEqual(proof['power_age'],1)
            plan['resource_decisions']['ollama']['ollama_reserve_bytes']=int(5.25*1024**3)
            (state/'titan-plan.json').write_text(json.dumps(plan))
            proof=d.design_review_snapshot(state,100)
            self.assertEqual(proof['ram_q'],[16,21])
            self.assertNotIn('ollama_reserve_bytes',json.dumps(proof))
            (state/'python-memory-recycle.json').write_text(json.dumps({"status":"restart_complete","updated_at":99,"private":"PRIVATE"}))
            proof=d.design_review_snapshot(state,100)
            self.assertEqual(proof["memory_recycle"],["restart_complete",1])
            (state/'console-scrollback-status.json').write_text(json.dumps({"status":"gain","before":18*1024**3//4,"after":22*1024**3//4,"updated_at":98,"private":"PRIVATE"}))
            proof=d.design_review_snapshot(state,100)
            self.assertEqual(proof["console_relief"],["gain",18,22,2])
            self.assertNotIn("PRIVATE",json.dumps(proof))
            (state/'python-memory-recycle.json').write_text(json.dumps({"status":"PRIVATE","updated_at":99}))
            self.assertNotIn("memory_recycle",d.design_review_snapshot(state,100))
            self.assertNotIn('statuses',proof)
            self.assertNotIn('PRIVATE',json.dumps(proof))
            self.assertLessEqual(len(zlib.compress(json.dumps(proof,separators=(',',':')).encode(),9)),446)
            # A fresher guard sample supersedes stale design metrics, without a new measurement.
            (state/'resource-status.json').write_text(json.dumps({'updated_at':100,'stage':'resource_guard','resources':{'available_memory_bytes':2*1024**3},'limits':{'proposals':0},'reasons':['windows_memory_reserve']}))
            proof=d.design_review_snapshot(state,101)
            self.assertEqual(proof['power'][-1],1)
            self.assertEqual(proof['power_reason_mask'],1<<6)
            self.assertEqual(proof['power_age'],1)
            # An unrelated stage must not overwrite the actual Ollama decision.
            (state/'resource-status.json').write_text(json.dumps({'updated_at':100,'stage':'webapp_editions','resources':{'available_memory_bytes':7*1024**3}}))
            self.assertEqual(d.design_review_snapshot(state,101)['power'][-1],2)

if __name__=="__main__": unittest.main()
