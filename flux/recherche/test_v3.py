import unittest, tempfile, pathlib, sqlite3
from load_v3 import build, synthetic
from server_v3 import search
class SearchTests(unittest.TestCase):
    def test_pagination_and_filters(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'test.db'; build(p,synthetic(100))
            with sqlite3.connect(p) as db:
                a=search(db,{'q':['stock'],'tech':['Python'],'limit':['7']})
                b=search(db,{'q':['stock'],'tech':['Python'],'limit':['7'],'after':[a['next']]})
                self.assertEqual(len(a['items']),7)
                self.assertTrue(all(x['tech']=='Python' for x in a['items']))
                self.assertFalse(set(x['id'] for x in a['items']) & set(x['id'] for x in b['items']))
                self.assertEqual(search(db,{'status':['available']})['items'],[])
                self.assertEqual(search(db,{'q':['inexistant']})['items'],[])
if __name__=='__main__': unittest.main()
