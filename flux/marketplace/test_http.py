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
