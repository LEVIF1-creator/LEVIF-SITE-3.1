import hashlib,io,json,os,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from import_private_staging import import_staging
from init_db import initialize
from import_catalogue import ingest
from qualify_release import qualify
from register_release import bind_offer
from server import application,fulfill

class PrivateStaging(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.inbox=self.root/"inbox"
        self.private=self.root/"private"
        self.public=self.root/"www"
        for p in (self.inbox/"objects",self.private,self.public):p.mkdir(parents=True)
        self.sku="FLUX-PY-TEST-001"
        self.make_archive("README.txt")
    def make_archive(self,member):
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,"w") as z:z.writestr(member,"Synthetic test fixture")
        self.payload=raw.getvalue()
        self.sha=hashlib.sha256(self.payload).hexdigest()
        self.key="objects/"+self.sha+".zip"
        (self.inbox/self.key).write_bytes(self.payload)
        self.manifest={"schema":1,"commercial_release":False,"payment_activation":False,"items":[dict(sku=self.sku,sha256=self.sha,object_key=self.key,status="staged_exact_zip",sale_enabled=False,commercial_review_required=True)]}
        self.save_manifest()
    def save_manifest(self):
        (self.inbox/"delivery-staging.json").write_text(json.dumps(self.manifest),encoding="utf8")
    def run_import(self,apply=False):
        return import_staging(self.inbox,self.private,self.public,apply)
    def test_exact_import_and_no_overwrite(self):
        self.assertEqual(self.run_import()["counts"],{"ready_to_import":1})
        self.assertFalse((self.private/"objects").exists())
        self.assertEqual(self.run_import(True)["counts"],{"imported_exact_zip":1})
        dest=self.private/self.key
        self.assertEqual(dest.read_bytes(),self.payload)
        self.assertEqual(self.run_import(True)["counts"],{"already_imported":1})
        dest.write_bytes(b"corrupted")
        self.assertEqual(self.run_import(True)["counts"],{"destination_conflict":1})
        self.assertEqual(dest.read_bytes(),b"corrupted")
        self.assertEqual((self.inbox/self.key).read_bytes(),self.payload)
    def test_reject_unsafe_and_changed(self):
        self.make_archive("../escape")
        self.assertEqual(self.run_import(True)["counts"],{"rejected_or_deferred":1})
        self.make_archive("README.txt")
        (self.inbox/self.key).write_bytes(b"changed")
        self.assertEqual(self.run_import(True)["counts"],{"rejected_or_deferred":1})
        self.manifest["items"][0]["object_key"]="../escape.zip"
        self.save_manifest()
        with self.assertRaises(ValueError):self.run_import(True)
        with self.assertRaises(ValueError):import_staging(self.inbox,self.public,self.public,True)
    def test_end_to_end_review_retired_http_remains_closed(self):
        self.run_import(True)
        dbpath=self.root/"market.db"
        initialize(dbpath)
        with closing(sqlite3.connect(dbpath)) as db:
            ingest(db,[dict(sku=self.sku,title="Fixture",description="Test",family="Python",occupation="Test",tier="Simple",price_cents=2900)])
            self.assertEqual(db.execute("SELECT count(*) FROM releases").fetchone()[0],0)
            review=dict(sku=self.sku,version="1",object_key=self.key,sha256=self.sha,runtime_test=True,business_review=False,privacy_review=True,license_review=True,documentation_review=True)
            with self.assertRaises(ValueError):qualify(db,self.private,review)
            review["business_review"]=True
            qualify(db,self.private,review)
            bind_offer(db,self.sku,"1","plink_fixture","price_fixture",2900,"eur","https://buy.stripe.com/fixture")
            self.assertEqual(db.execute("SELECT enabled FROM offers").fetchone()[0],0)
        sid="cs_test_"+"a"*32
        session=dict(id=sid,payment_status="paid",status="complete",mode="payment",payment_link="plink_fixture",amount_total=2900,currency="eur",customer_details={"email":"fixture@example.invalid"},line_items={"data":[{"quantity":1,"price":{"id":"price_fixture"}}],"has_more":False})
        def request(path,method="GET",cookie="",query=""):
            raw=json.dumps({"session_id":sid}).encode()
            response=[]
            env=dict(REQUEST_METHOD=method,PATH_INFO=path,QUERY_STRING=query,CONTENT_LENGTH=str(len(raw)),HTTP_ORIGIN="https://levif-art.fr",HTTP_COOKIE=cookie)
            env["wsgi.input"]=io.BytesIO(raw)
            body=b"".join(application(env,lambda status,headers:response.append((status,dict(headers)))))
            return response[0][0],response[0][1],body
        with patch.dict(os.environ,{"FLUX_MARKET_DB":str(dbpath),"FLUX_PRIVATE_FILES":str(self.private),"FLUX_ORDER_SECRET":"fixture-only","FLUX_CHECKOUT_OPEN":"false"}),patch("server.stripe_session",return_value=session) as stripe:
            self.assertIsNone(json.loads(request("/product",query="sku="+self.sku)[2])["checkout"])
            # Retain exact local registration, hash, and purchase-helper evidence.
            # The insecure legacy HTTP path is no longer a delivery success criterion.
            with closing(sqlite3.connect(dbpath)) as db,db:
                db.row_factory=sqlite3.Row
                session["payment_status"]="unpaid"
                with self.assertRaises(ValueError):fulfill(db,session)
                session["payment_status"]="paid"
                token=fulfill(db,session)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],1)
            self.assertEqual((self.private/self.key).read_bytes(),self.payload)
            cookie="flux_purchase="+token
            for path,method,current_cookie in (("/download","GET",""),("/unlock","POST",""),("/download","GET",cookie)):
                status,headers,body=request(path,method,cookie=current_cookie)
                self.assertEqual(status,"503 Service Unavailable")
                self.assertNotIn("Set-Cookie",headers)
                self.assertFalse(json.loads(body)["checkout_open"])
            (self.private/self.key).write_bytes(b"tampered")
            with closing(sqlite3.connect(dbpath)) as db,db:
                db.row_factory=sqlite3.Row
                with self.assertRaises(ValueError):qualify(db,self.private,review)
                db.execute("UPDATE orders SET revoked=1")
            self.assertEqual(request("/download",cookie=cookie)[0],"503 Service Unavailable")
            stripe.assert_not_called()
