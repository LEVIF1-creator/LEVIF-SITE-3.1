import json
import pathlib
import sqlite3
import tempfile
import unittest
from catalog_api_v1 import build, query

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.db = self.root / 'index.sqlite'
        self.rows = [{'id': 'a', 'name': 'Électricien'}, {'id': 'b', 'name': 'Electricien industriel'}, {'id': 'c', 'name': 'Boulanger'}]
        self.write_fixture(self.rows)
    def write_fixture(self, rows, file='part.json', count=None):
        (self.root / 'part.json').write_text(json.dumps(rows), encoding='utf8')
        (self.root / 'partition-manifest.json').write_text(json.dumps({'partitions':[{'file':file,'domains':len(rows) if count is None else count}]}), encoding='utf8')
    def test_search_pagination_status(self):
        self.assertEqual(build(self.root,self.db),3)
        with sqlite3.connect(self.db) as c:
            first=query(c,'electricien',limit=1)
            self.assertEqual(first['next'],'a')
            self.assertEqual(first['items'][0]['status'],'Bientôt disponible')
            self.assertEqual(len(first['items'][0]['gammes']),3)
            second=query(c,'electricien',after=first['next'],limit=1)
            self.assertEqual(second['items'][0]['id'],'b')
            self.assertIsNone(second['next'])
            self.assertEqual(query(c,'absent')['items'],[])
    def test_limits_and_injection(self):
        build(self.root,self.db)
        with sqlite3.connect(self.db) as c:
            for n in (0,101):
                with self.assertRaises(ValueError): query(c,limit=n)
            with self.assertRaises(ValueError): query(c,'x'*161)
            self.assertEqual(query(c,"' OR 1=1 --")['items'],[])
            self.assertEqual(c.execute('SELECT count(*) FROM domains').fetchone()[0],3)
    def test_duplicate_preserves_previous_index(self):
        build(self.root,self.db)
        self.write_fixture(self.rows+[self.rows[0]])
        with self.assertRaises(sqlite3.IntegrityError): build(self.root,self.db)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM domains').fetchone()[0],3)
    def test_bad_manifest(self):
        self.write_fixture(self.rows,count=99)
        with self.assertRaises(ValueError): build(self.root,self.db)
        self.write_fixture(self.rows,file='../outside.json')
        with self.assertRaises(ValueError): build(self.root,self.db)

if __name__ == '__main__':
    unittest.main()
