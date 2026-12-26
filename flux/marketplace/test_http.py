from contextlib import closing
import unittest,tempfile,os,pathlib,sqlite3,io,json
from unittest.mock import patch
from init_db import initialize
from import_catalogue import ingest
from server import application,fulfill
class HTTP(unittest.TestCase):
    def test_public_routes_closed_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            p=str(pathlib.Path(d)/'market.db');initialize(p)
            with closing(sqlite3.connect(p)) as db, db:
                ingest(db,[dict(sku='FIXTURE',title='Gestion stock',description='Test',family='Python',occupation='Commerce',tier='Essentiel',price_cents=2900)])
            initialize(p)
            def request(path,query=''):
                status=[]
                body=b''.join(application({'REQUEST_METHOD':'GET','PATH_INFO':path,'QUERY_STRING':query,'wsgi.input':io.BytesIO()},lambda s,h:status.append(s)))
                return status[0],json.loads(body)
            with patch.dict(os.environ,{'FLUX_MARKET_DB':p,'FLUX_CHECKOUT_OPEN':'false'}):
                s,x=request('/catalogue','q=stock&family=Python');self.assertEqual(s,'200 OK');self.assertEqual(len(x['items']),1)
                s,x=request('/product','sku=FIXTURE');self.assertEqual(s,'200 OK');self.assertIsNone(x['checkout'])
                self.assertEqual(request('/product','sku=missing')[0],'404 Not Found')
                self.assertEqual(request('/download')[0],'503 Service Unavailable')

    def test_retired_http_closed_and_exact_offer_helper_remains_offline(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d); p=str(root/'market.db');initialize(p)
            payload=b'fixture archive';(root/'fixture.zip').write_bytes(payload)
            with closing(sqlite3.connect(p)) as db, db:
                ingest(db,[dict(sku='FIXTURE',title='Stock',description='Test',family='Python',occupation='Commerce',tier='Essentiel',price_cents=2900)])
                db.execute("INSERT INTO releases VALUES(?,?,?,?,1)",('FIXTURE','1','fixture.zip',hashlib.sha256(payload).hexdigest()))
                db.execute("INSERT INTO offers VALUES(?,?,?,?,?,?,?,0)",('plink_fixture','FIXTURE','1','price_fixture',2900,'eur','https://buy.stripe.com/fixture'))
            sid='cs_test_'+'a'*32
            session=dict(id=sid,payment_status='paid',status='complete',mode='payment',payment_link='plink_fixture',amount_total=2900,currency='eur',customer_details={'email':'fixture@example.invalid'},line_items={'data':[{'quantity':1,'price':{'id':'price_fixture'}}],'has_more':False})
            def request(path,method='POST',cookie='',origin='https://levif-art.fr'):
                raw=json.dumps({'session_id':sid}).encode(); response=[]
                env={'REQUEST_METHOD':method,'PATH_INFO':path,'CONTENT_LENGTH':str(len(raw)),'wsgi.input':io.BytesIO(raw),'HTTP_ORIGIN':origin,'HTTP_COOKIE':cookie}
                body=b''.join(application(env,lambda status,headers:response.append((status,dict(headers)))))
                return response[0][0],response[0][1],body
            with patch.dict(os.environ,{'FLUX_MARKET_DB':p,'FLUX_PRIVATE_FILES':d,'FLUX_ORDER_SECRET':'fixture-secret','FLUX_CHECKOUT_OPEN':'false'}),patch('server.stripe_session',return_value=session) as stripe:
                # The old business-logic helper is exercised directly in a disposable DB.
                # Positive HTTP delivery is now covered by V17 authenticated encrypted tests.
                with closing(sqlite3.connect(p)) as db, db:
                    db.row_factory=sqlite3.Row
                    session['payment_status']='unpaid'
                    with self.assertRaises(ValueError):fulfill(db,session)
                    session['payment_status']='paid';session['amount_total']=1
                    with self.assertRaises(ValueError):fulfill(db,session)
                    session['amount_total']=2900
                    token=fulfill(db,session)
                    self.assertEqual(token,fulfill(db,session))
                    stored=db.execute('SELECT token_hash,revoked FROM orders').fetchall()
                    self.assertEqual(len(stored),1)
                    self.assertEqual(stored[0]['token_hash'],hashlib.sha256(token.encode()).hexdigest())
                    self.assertEqual(stored[0]['revoked'],0)
                cookie='flux_purchase='+token
                for path,method,supplied_cookie,origin in (
                        ('/download','GET','','https://levif-art.fr'),
                        ('/unlock','POST','','https://example.invalid'),
                        ('/unlock','POST','','https://levif-art.fr'),
                        ('/download','GET',cookie,'https://levif-art.fr')):
                    status,headers,body=request(path,method,supplied_cookie,origin)
                    self.assertEqual(status,'503 Service Unavailable')
                    self.assertNotIn('Set-Cookie',headers)
                    self.assertFalse(json.loads(body)['checkout_open'])
                with closing(sqlite3.connect(p)) as db, db:
                    self.assertEqual(db.execute('SELECT count(*) FROM orders').fetchone()[0],1)
                    db.execute('UPDATE orders SET revoked=1')
                self.assertEqual(request('/unlock')[0],'503 Service Unavailable')
                self.assertEqual(request('/download','GET',cookie)[0],'503 Service Unavailable')
                stripe.assert_not_called()
