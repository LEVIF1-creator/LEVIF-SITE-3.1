import unittest,tempfile,pathlib,sqlite3,zipfile,hashlib,os,hmac,json
from unittest.mock import patch
from import_catalogue import ingest
from register_release import register,bind_offer
from server import fulfill,signature
class Marketplace(unittest.TestCase):
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d); db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
            db.executescript(pathlib.Path(__file__).with_name('schema.sql').read_text())
            product=dict(sku='TEST-1',title='Test',description='Fixture',family='Python',occupation='Test',tier='Essentiel',price_cents=2900)
            ingest(db,[product]);ingest(db,[product])
            self.assertEqual(db.execute('SELECT count(*) FROM products').fetchone()[0],1)
            with self.assertRaises(ValueError):ingest(db,[dict(product,title='Conflict')])
            p=root/'test.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('README.txt','test fixture')
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):register(db,root,'TEST-1','1','test.zip','bad')
            register(db,root,'TEST-1','1','test.zip',digest)
            bind_offer(db,'TEST-1','1','plink_test','price_test',2900,'eur','https://buy.stripe.com/test_fixture')
            self.assertEqual(db.execute('SELECT enabled FROM offers').fetchone()[0],0)
            session=dict(id='cs_fixture',payment_status='paid',status='complete',mode='payment',payment_link='plink_test',amount_total=2900,currency='eur',customer_details={'email':'fixture@example.invalid'},line_items={'data':[{'quantity':1,'price':{'id':'price_test'}}]})
            with patch.dict(os.environ,{'FLUX_ORDER_SECRET':'fixture-secret'}):
                with self.assertRaises(ValueError):fulfill(db,dict(session,amount_total=1))
                token=fulfill(db,session);self.assertEqual(token,fulfill(db,session))
                self.assertEqual(db.execute('SELECT count(*) FROM orders').fetchone()[0],1)
                self.assertEqual(db.execute('SELECT token_hash FROM orders').fetchone()[0],hashlib.sha256(token.encode()).hexdigest())
    def test_signature(self):
        raw=b'{}';ts='1000';secret='fixture';sig=hmac.new(secret.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
        self.assertTrue(signature(raw,'t='+ts+',v1='+sig,secret,1000))
        self.assertFalse(signature(raw,'t='+ts+',v1='+sig,secret,1400))
        self.assertFalse(signature(b'bad','t='+ts+',v1='+sig,secret,1000))
