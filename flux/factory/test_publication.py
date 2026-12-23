import base64, io, json, unittest
from unittest.mock import patch
from urllib.error import HTTPError
from factory import _publish_legacy_catalog as publish_catalog

def response(value):
    return io.BytesIO(json.dumps(value).encode())

def remote(products, sha):
    return response({"sha":sha,"content":base64.b64encode(json.dumps({"schema":1,"products":products}).encode()).decode()})

class PublicationTests(unittest.TestCase):
    @patch.dict("os.environ",{"FLUX_CATALOG_TOKEN":"synthetic"})
    @patch("time.sleep")
    @patch("urllib.request.urlopen")
    def test_conflict_retry_preserves_concurrent_and_old_versions(self,open_url,sleep):
        a={"sku":"FLUX-A","sha256":"old","payment_enabled":False}
        b={"sku":"FLUX-B","sha256":"new","payment_enabled":False}
        c={"sku":"FLUX-C","sha256":"concurrent","payment_enabled":False}
        open_url.side_effect=[remote([a],"sha1"),HTTPError("https://example.invalid",409,"conflict",{},None),remote([a,c],"sha2"),response({})]
        result=publish_catalog({"products":[dict(a,sha256="different"),b]})
        self.assertEqual(result,{"remote_count":3,"added_metadata":1,"version_conflicts":["FLUX-A"],"attempts":2})
        payload=json.loads(open_url.call_args.args[0].data)
        self.assertEqual(payload["sha"],"sha2")
        self.assertEqual(json.loads(base64.b64decode(payload["content"]))["products"],[a,b,c])
        sleep.assert_called_once_with(1)
    @patch.dict("os.environ",{"FLUX_CATALOG_TOKEN":"synthetic"})
    @patch("urllib.request.urlopen")
    def test_no_change_does_not_write(self,open_url):
        a={"sku":"FLUX-A","sha256":"same"}
        open_url.return_value=remote([a],"sha")
        self.assertEqual(publish_catalog({"products":[a]})["added_metadata"],0)
        self.assertEqual(open_url.call_count,1)
    @patch.dict("os.environ",{"FLUX_CATALOG_TOKEN":"synthetic"})
    @patch("urllib.request.urlopen")
    def test_duplicate_remote_rejected(self,open_url):
        a={"sku":"FLUX-A","sha256":"same"}
        open_url.return_value=remote([a,a],"sha")
        with self.assertRaises(ValueError):publish_catalog({"products":[a]})
        self.assertEqual(open_url.call_count,1)

    @patch.dict("os.environ",{"FLUX_CATALOG_TOKEN":"synthetic"})
    @patch("urllib.request.urlopen")
    def test_placeholder_title_enriched_without_changing_existing_product(self,open_url):
        sku="FLUX-PY-INNOV-"+"A"*64
        a={"sku":sku,"sha256":"same","payment_enabled":False,"status":"fixture_tested","title":sku.removeprefix("FLUX-PY-").replace("-"," ").title(),"price_cents":3900}
        candidate=dict(a,title="Contrôle des versions de registres",price_cents=1)
        open_url.side_effect=[remote([a],"sha"),response({})]
        self.assertEqual(publish_catalog({"products":[candidate]})["added_metadata"],0)
        payload=json.loads(open_url.call_args.args[0].data)
        result=json.loads(base64.b64decode(payload["content"]))["products"][0]
        self.assertEqual(result["title"],candidate["title"])
        self.assertEqual(result["price_cents"],3900)
        self.assertEqual(result["sha256"],"same")

    @patch.dict("os.environ",{"FLUX_CATALOG_TOKEN":"synthetic"})
    @patch("urllib.request.urlopen")
    def test_exact_occupation_metadata_enrichment_keeps_price_and_no_sale(self,open_url):
        sku="FLUX-PY-INNOV-"+"A"*64
        old={"sku":sku,"sha256":"same","payment_enabled":False,"status":"fixture_tested","title":"Existing","price_cents":3900}
        new=dict(old,occupation_codes=["D1438","D1438"],price_cents=1)
        open_url.side_effect=[remote([old],"sha"),response({})]
        self.assertEqual(publish_catalog({"products":[new]})["added_metadata"],0)
        data=json.loads(base64.b64decode(json.loads(open_url.call_args.args[0].data)["content"]))["products"][0]
        self.assertEqual(data,dict(old,occupation_codes=["D1438"]))
        open_url.reset_mock(side_effect=True)
        open_url.return_value=remote([old],"sha")
        publish_catalog({"products":[dict(new,occupation_codes=["PRIVATE"])]})
        self.assertEqual(open_url.call_count,1)
        open_url.reset_mock()
        open_url.return_value=remote([old],"sha")
        publish_catalog({"products":[dict(new,sha256="wrong")]})
        self.assertEqual(open_url.call_count,1)
