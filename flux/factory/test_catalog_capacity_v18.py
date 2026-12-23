import base64, io, json, os, unittest
from unittest.mock import patch
import factory
def product(sku,title="Produit test",sha="a"*64):
    return {"sku":sku,"title":title,"brand":"LEVIF FLUX","family":"Python","status":"fixture_tested","payment_enabled":False,"sha256":sha}
def response(products, **kw):
    raw=json.dumps({"schema":1,"products":products},ensure_ascii=False).encode("utf8")
    return io.BytesIO(json.dumps({"sha":"test","size":len(raw),"content":base64.b64encode(raw).decode(),**kw}).encode())
class CatalogCapacity(unittest.TestCase):
    def test_refuse_new_oversize_without_put(self):
        old=product("FLUX-PY-OLD",title="é"*450000)
        with patch.dict(os.environ,{"FLUX_CATALOG_TOKEN":"synthetic"}),patch("urllib.request.urlopen",return_value=response([old])) as req:
            with self.assertRaises(factory.CatalogCapacityError):factory._publish_legacy_catalog({"schema":1,"products":[product("FLUX-PY-NEW")]})
            self.assertEqual(req.call_count,1)
    def test_refuse_provider_omitted_content(self):
        with patch.dict(os.environ,{"FLUX_CATALOG_TOKEN":"synthetic"}),patch("urllib.request.urlopen",return_value=response([],size=1000001,content="")) as req:
            with self.assertRaises(factory.CatalogCapacityError):factory._publish_legacy_catalog({"schema":1,"products":[product("FLUX-PY-NEW")]})
            self.assertEqual(req.call_count,1)
    def test_small_additive_update(self):
        old=product("FLUX-PY-OLD")
        new=product("FLUX-PY-NEW",sha="b"*64)
        with patch.dict(os.environ,{"FLUX_CATALOG_TOKEN":"synthetic"}),patch("urllib.request.urlopen",side_effect=[response([old]),io.BytesIO(b'{}')]) as req:
            r=factory._publish_legacy_catalog({"schema":1,"products":[new]})
            self.assertEqual(r["remote_count"],2);self.assertEqual(r["added_metadata"],1)
            put=req.call_args_list[1].args[0]
            contents=json.loads(base64.b64decode(json.loads(put.data)["content"]))
            self.assertEqual(contents["products"],[new,old])
            self.assertEqual(json.loads(put.data)["sha"],"test")
    def test_no_overwrite_on_conflict(self):
        old=product("FLUX-PY-OLD")
        with patch.dict(os.environ,{"FLUX_CATALOG_TOKEN":"synthetic"}),patch("urllib.request.urlopen",return_value=response([old])) as req:
            r=factory._publish_legacy_catalog({"schema":1,"products":[product(old["sku"],sha="b"*64)]})
            self.assertEqual(r["version_conflicts"],[old["sku"]])
            self.assertEqual(req.call_count,1)
if __name__=="__main__":unittest.main()
