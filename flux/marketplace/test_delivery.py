import unittest,sqlite3,hmac,hashlib
from delivery_worker import deliver
class Delivery(unittest.TestCase):
    def test_delivery_retry_and_deduplication(self):
        db=sqlite3.connect(':memory:')
        db.execute('CREATE TABLE orders(session_id TEXT PRIMARY KEY,email TEXT,token_hash TEXT,created INTEGER,revoked INTEGER)')
        token=hmac.new(b'secret',b'cs_fixture',hashlib.sha256).hexdigest()
        db.execute('INSERT INTO orders VALUES(?,?,?,?,?)',('cs_fixture','test@example.invalid',hashlib.sha256(token.encode()).hexdigest(),1,0))
        db.commit()
        def fail(*args):raise OSError('fixture')
        with self.assertRaises(OSError):deliver(db,fail,'secret')
        sent=[]
        self.assertEqual(deliver(db,lambda *a:sent.append(a),'secret'),1)
        self.assertEqual(deliver(db,lambda *a:sent.append(a),'secret'),0)
        self.assertEqual(sent,[('test@example.invalid',token)])
