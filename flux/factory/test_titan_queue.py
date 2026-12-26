import sqlite3,unittest
import titan_queue as q

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        q.init(self.db)
        self.spec=dict(generator="utility",generator_version="v1",functional_contract="sum",inputs=["a"],outputs=["total"],acceptance_tests={"a":1})
    def test_dedup(self):
        a=q.enqueue(self.db,self.spec)
        b=q.enqueue(self.db,dict(self.spec,title="other"))
        self.assertEqual(a,b)
        self.assertEqual(q.metrics(self.db)["tasks"],{"pending":1})
    def test_recovery(self):
        key=q.enqueue(self.db,self.spec)
        old=q.claim(self.db)[0]
        with self.db:self.db.execute("UPDATE titan_tasks SET lease_until=0")
        new=q.claim(self.db)[0]
        self.assertFalse(q.finish(self.db,key,old["lease_token"],"a"*64))
        self.assertTrue(q.finish(self.db,key,new["lease_token"],"b"*64))
        self.assertEqual(q.metrics(self.db)["tasks"],{"built":1})
    def test_retry_limit(self):
        key=q.enqueue(self.db,self.spec)
        for _ in range(5):
            task=q.claim(self.db)[0]
            self.assertTrue(q.finish(self.db,key,task["lease_token"],error="test"))
        self.assertEqual(q.claim(self.db),[])
        self.assertEqual(q.metrics(self.db)["tasks"],{"review":1})
    def test_invalid_contract(self):
        with self.assertRaises(ValueError):q.enqueue(self.db,{})
    def test_invalid_digest(self):
        key=q.enqueue(self.db,self.spec)
        task=q.claim(self.db)[0]
        with self.assertRaises(ValueError):q.finish(self.db,key,task["lease_token"],"bad")

    def test_retry_delay_does_not_block_other_work(self):
        key=q.enqueue(self.db,self.spec)
        task=q.claim(self.db)[0]
        self.assertTrue(q.finish(self.db,key,task["lease_token"],error="OSError",retry_delay=300))
        other=q.enqueue(self.db,dict(self.spec,generator_version="v2"))
        self.assertEqual(q.claim(self.db)[0]["id"],other)
        self.assertEqual(q.claim(self.db),[])
        with self.db:self.db.execute("UPDATE titan_tasks SET retry_after=0 WHERE id=?",(key,))
        self.assertEqual(q.claim(self.db)[0]["id"],key)
class ArtifactRecoveryTests(unittest.TestCase):
    def test_exact_restore_and_conflicting_destination(self):
        self.check_layout(False)
        self.check_layout(True)

    def check_layout(self,inside_checkout):
        import hashlib,tempfile,zipfile
        from pathlib import Path
        import titan_build
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            if inside_checkout:
                checkout=root/"legacy-repo";checkout.mkdir()
                (checkout/".git").mkdir()
                root=checkout/"TITAN-DATA";root.mkdir()
            output=root/"output"/"utilities";output.mkdir(parents=True)
            from factory_control import private_staging_root
            staging,location=private_staging_root(root,Path(titan_build.__file__).resolve().parents[2])
            self.assertEqual(location,"external_checkout_sibling" if inside_checkout else "data_directory")
            backup=staging/"objects";backup.mkdir(parents=True)
            if inside_checkout:self.assertFalse(backup.is_relative_to(checkout))
            data=root/"original.zip"
            with zipfile.ZipFile(data,"w") as z:z.writestr("README.txt","fixture")
            key=hashlib.sha256(data.read_bytes()).hexdigest()
            (backup/(key+".zip")).write_bytes(data.read_bytes())
            db=sqlite3.connect(":memory:")
            self.addCleanup(db.close);q.init(db)
            spec=dict(generator="utility",generator_version="v1",functional_contract="sum",inputs=["a"],outputs=["total"],acceptance_tests={"a":1})
            task_id=q.enqueue(db,spec);task=q.claim(db)[0];q.finish(db,task_id,task["lease_token"],key)
            contracts={"v1":("FLUX-PY-TEST-001",None)}
            destination=output/"FLUX-PY-TEST-001.zip"
            def inspect(path):
                with zipfile.ZipFile(path) as z:self.assertIsNone(z.testzip())
            def privacy(z):self.assertEqual(z.read("README.txt"),b"fixture")
            def reconcile():
                with db:db.execute("DELETE FROM artifact_recovery_cursor") if db.execute("SELECT 1 FROM sqlite_master WHERE name='artifact_recovery_cursor'").fetchone() else None
                return titan_build.reconcile_built(db,root,contracts,inspect,privacy)
            self.assertEqual(reconcile()["counts"],{"restored":1})
            self.assertEqual(destination.read_bytes(),data.read_bytes())
            self.assertEqual(q.metrics(db)["tasks"],{"built":1})
            destination.write_bytes(b"conflict")
            self.assertEqual(reconcile()["counts"],{"archive_conflict":1})
            self.assertEqual(destination.read_bytes(),b"conflict")
            self.assertEqual(q.metrics(db)["tasks"],{"review":1})
            destination.unlink()
            self.assertEqual(reconcile()["counts"],{"restored":1})
            self.assertEqual(q.metrics(db)["tasks"],{"built":1})
            destination.unlink();(backup/(key+".zip")).write_bytes(b"corrupt")
            self.assertEqual(reconcile()["counts"],{"archive_missing":1})
            self.assertFalse(destination.exists())
            self.assertEqual(db.execute("SELECT state,artifact_sha256 FROM titan_tasks").fetchone(),("review",key))

class DigestIndexTests(unittest.TestCase):
    def test_digest_index_is_added_idempotently_without_changing_tasks(self):
        import sqlite3,titan_queue
        from contextlib import closing
        with closing(sqlite3.connect(':memory:')) as db:
            titan_queue.init(db)
            db.execute("INSERT INTO titan_tasks(id,spec,state,artifact_sha256) VALUES('a','{}','built',?)",('a'*64,))
            db.execute("DROP INDEX titan_task_digest");db.commit()
            original=db.execute("SELECT * FROM titan_tasks").fetchall()
            titan_queue.init(db);titan_queue.init(db)
            self.assertEqual(db.execute("SELECT * FROM titan_tasks").fetchall(),original)
            plan=db.execute("EXPLAIN QUERY PLAN SELECT spec FROM titan_tasks WHERE state='built' AND artifact_sha256=?",('a'*64,)).fetchall()
            self.assertTrue(any('titan_task_digest' in row[3] for row in plan),plan)

if __name__=="__main__":unittest.main()
