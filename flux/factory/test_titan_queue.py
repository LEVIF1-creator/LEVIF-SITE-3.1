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
if __name__=="__main__":unittest.main()
