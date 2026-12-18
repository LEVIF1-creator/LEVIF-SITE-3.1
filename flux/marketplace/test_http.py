from contextlib import closing
import unittest,tempfile,os,pathlib,sqlite3,io,json
from unittest.mock import patch
from init_db import initialize
from import_catalogue import ingest
from server import application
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
                self.assertEqual(request('/download')[0],'401 Unauthorized')

    def test_return_unlock_only_paid_exact_offer(self):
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
            with patch.dict(os.environ,{'FLUX_MARKET_DB':p,'FLUX_PRIVATE_FILES':d,'FLUX_ORDER_SECRET':'fixture-secret','FLUX_CHECKOUT_OPEN':'false'}),patch('server.stripe_session',return_value=session):
                self.assertEqual(request('/download','GET')[0],'401 Unauthorized')
                self.assertEqual(request('/unlock',origin='https://example.invalid')[0],'403 Forbidden')
                session['payment_status']='unpaid'
                self.assertEqual(request('/unlock')[0],'409 Conflict')
                session['payment_status']='paid';session['amount_total']=1
                self.assertEqual(request('/unlock')[0],'400 Bad Request')
                session['amount_total']=2900
                status,headers,body=request('/unlock')
                self.assertEqual(status,'200 OK');self.assertEqual(json.loads(body)['sku'],'FIXTURE')
                cookie=headers['Set-Cookie'].split(';')[0]
                self.assertIn('HttpOnly',headers['Set-Cookie'])
                self.assertEqual(request('/download','GET',cookie)[2],payload)
                self.assertEqual(request('/unlock')[0],'200 OK')
                with closing(sqlite3.connect(p)) as db, db:
                    self.assertEqual(db.execute('SELECT count(*) FROM orders').fetchone()[0],1)
                    db.execute('UPDATE orders SET revoked=1')
                self.assertEqual(request('/unlock')[0],'403 Forbidden')
                self.assertEqual(request('/download','GET',cookie)[0],'404 Not Found')
