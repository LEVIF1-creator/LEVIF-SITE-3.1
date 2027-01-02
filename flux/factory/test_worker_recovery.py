"""Disposable process crash and lease recovery; never uses user's PC or data."""
import hashlib,json,os,sqlite3,subprocess,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import factory,titan_queue as q,titan_build,build_utilities,titan_innovation
from contextlib import closing

HERE=Path(__file__).resolve().parent
SKU="FLUX-PY-RECOVERY-FIXTURE"
SPEC=build_utilities.CURATED_WORKFLOWS["ECOM-PROMOTION-MARGIN"]

def task_spec():
    h,c,f,e,body=SPEC
    return dict(generator="utility",generator_version=hashlib.sha256(build_utilities.source(h,c,body).encode()).hexdigest(),
                functional_contract="test fixture",inputs=["a"],outputs=["b"],acceptance_tests={"a":1})

CHILD="""
import sys,os,time,sqlite3,json,subprocess
from pathlib import Path
from unittest.mock import patch
import factory,titan_queue as q,titan_build,build_utilities,titan_innovation
from test_worker_recovery import SKU,SPEC,task_spec
state=Path(sys.argv[1])
with factory.acquire_cycle_lock(state) as lock,q.cycle_owner(state,lock):
    db=sqlite3.connect(state/'titan-queue.db')
    titan_innovation.init(db)
    q.init(db)
    key=q.enqueue(db,task_spec())
    if sys.argv[2]=='hold':
        claim=q.claim(db,thread_owned=True)[0]
        (state/'entered').write_text(json.dumps(claim))
        time.sleep(60)
    elif sys.argv[2]=='orphan':
        def abandon(cmd,**kwargs):
            # Real verifier command from build_one, delayed in a separate
            # process so it survives the factory parent's abrupt exit.
            worker_code='import sys,time,subprocess;from pathlib import Path;release=Path(sys.argv[1]);done=Path(sys.argv[2]);deadline=time.monotonic()+15;exec("while not release.exists() and time.monotonic()<deadline: time.sleep(.02)");r=subprocess.call(sys.argv[3:]);done.write_text(str(r))'
            release=state/'orphan-release'
            done=state/'orphan-done'
            child=subprocess.Popen([sys.executable,'-c',worker_code,str(release),str(done),*cmd],
                                   stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
            (state/'orphan-receipt').write_text(json.dumps({'pid':child.pid,'staging':cmd[-1]}))
            os._exit(79)
        with patch.dict(build_utilities.PROGRAMS,{SKU:SPEC},clear=True),patch.object(build_utilities.subprocess,'run',side_effect=abandon):
            titan_build.run(db,state,factory.inspect,factory.privacy_gate,limit=1)
    else:
        def crash(*args,**kwargs):os._exit(79)
        with patch.dict(build_utilities.PROGRAMS,{SKU:SPEC},clear=True),patch.object(q,'finish',side_effect=crash):
            titan_build.run(db,state,factory.inspect,factory.privacy_gate,limit=1)
"""

class WorkerRecovery(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state=Path(self.temp.name).resolve()
    def spawn(self,mode):
        scratch=self.state/"synthetic-temp";scratch.mkdir(exist_ok=True)
        child=subprocess.Popen([sys.executable,"-c",CHILD,str(self.state),mode],cwd=HERE,
                               env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",TMPDIR=str(scratch),TEMP=str(scratch),TMP=str(scratch)),
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.addCleanup(self.stop,child);return child
    def stop(self,child):
        if child.poll() is None:child.kill()
        child.communicate(timeout=10)
    def test_exact_archive_promoted_before_crash_is_reconciled_without_wait(self):
        child=self.spawn("crash")
        out,err=child.communicate(timeout=45)
        self.assertEqual(child.returncode,79,(out,err))
        dest=self.state/"output"/"utilities"/(SKU+".zip")
        digest=hashlib.sha256(dest.read_bytes()).hexdigest();inode=dest.stat().st_ino
        with closing(sqlite3.connect(self.state/"titan-queue.db")) as db:
            row=db.execute("select id,lease_until,lease_token,cycle_owner from titan_tasks").fetchone()
            self.assertGreater(row[1],time.time()+1700)
            self.assertIsNotNone(row[3])
            self.assertEqual(q.claim(db),[]) # Original behavior: 30m wait
            self.assertEqual(q.recover_interrupted(db),{"requeued":0,"review":0})
            with factory.acquire_cycle_lock(self.state) as lock,q.cycle_owner(self.state,lock):
                self.assertEqual(q.recover_interrupted(db),{"requeued":1,"review":0})
                self.assertFalse(q.finish(db,row[0],row[2],digest))
                with patch.dict(build_utilities.PROGRAMS,{SKU:SPEC},clear=True):
                    self.assertTrue(titan_build.run(db,self.state,factory.inspect,factory.privacy_gate,limit=1)[0]["built"])
                self.assertEqual(q.metrics(db)["tasks"],{"built":1})
                self.assertEqual(db.execute("select artifact_sha256 from titan_tasks").fetchone()[0],digest)
        self.assertEqual(hashlib.sha256(dest.read_bytes()).hexdigest(),digest)
        self.assertEqual(dest.stat().st_ino,inode)
        self.assertEqual(len(list(dest.parent.glob("*.zip"))),1)

    def test_surviving_verifier_is_staging_only_and_cannot_duplicate_promotion(self):
        child=self.spawn("orphan");out,err=child.communicate(timeout=45)
        self.assertEqual(child.returncode,79,(out,err))
        receipt=json.loads((self.state/"orphan-receipt").read_text())
        self.assertTrue(Path(receipt["staging"]).is_relative_to(self.state/"synthetic-temp"))
        release=self.state/"orphan-release";done=self.state/"orphan-done"
        def release_orphan():
            release.touch()
            deadline=time.monotonic()+18
            while not done.exists() and time.monotonic()<deadline:time.sleep(.02)
        self.addCleanup(release_orphan)
        dest=self.state/"output"/"utilities"/(SKU+".zip")
        self.assertFalse(dest.exists())
        self.assertFalse(done.exists())
        with closing(sqlite3.connect(self.state/"titan-queue.db")) as db:
            with factory.acquire_cycle_lock(self.state) as lock,q.cycle_owner(self.state,lock):
                self.assertEqual(q.recover_interrupted(db),{"requeued":1,"review":0})
                with patch.dict(build_utilities.PROGRAMS,{SKU:SPEC},clear=True):
                    self.assertTrue(titan_build.run(db,self.state,factory.inspect,factory.privacy_gate,limit=1)[0]["built"])
                self.assertFalse(done.exists())
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
                release_orphan()
                self.assertEqual(done.read_text(),"0")
                self.assertEqual(q.metrics(db)["tasks"],{"built":1})
        self.assertEqual(hashlib.sha256(dest.read_bytes()).hexdigest(),digest)
        self.assertEqual(len(list(dest.parent.glob("*.zip"))),1)

    def test_live_worker_and_legacy_claim_cannot_be_taken(self):
        child=self.spawn("hold")
        deadline=time.monotonic()+15
        while not (self.state/"entered").exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.02)
        self.assertTrue((self.state/"entered").exists())
        with closing(sqlite3.connect(self.state/"titan-queue.db")) as db:
            self.assertEqual(q.recover_interrupted(db),{"requeued":0,"review":0})
            with self.assertRaises(factory.CycleLockError):factory.acquire_cycle_lock(self.state)
            # Even a plain file handle cannot bypass the tagged owner's OS lock.
            with (self.state/"cycle.lock").open("a+b") as unchecked:
                with self.assertRaises(OSError):
                    with q.cycle_owner(self.state,unchecked):pass
            legacy=q.enqueue(db,dict(task_spec(),generator_version="legacy"))
            q.claim(db)  # old untagged claim
            self.stop(child)
            with factory.acquire_cycle_lock(self.state) as lock,q.cycle_owner(self.state,lock):
                self.assertEqual(q.recover_interrupted(db),{"requeued":1,"review":0})
                self.assertEqual(db.execute("select state,cycle_owner from titan_tasks where id=?",(legacy,)).fetchone(),("running",None))
                tagged=q.claim(db,thread_owned=True)[0]
                self.assertEqual(q.recover_interrupted(db),{"requeued":0,"review":0})
                with db:db.execute("update titan_tasks set attempts=5 where id=?",(tagged["id"],))
            with factory.acquire_cycle_lock(self.state) as lock,q.cycle_owner(self.state,lock):
                self.assertEqual(q.recover_interrupted(db),{"requeued":0,"review":1})
                self.assertEqual(db.execute("select state,error from titan_tasks where id=?",(tagged["id"],)).fetchone(),("review","worker_interrupted"))

if __name__=="__main__":unittest.main()
