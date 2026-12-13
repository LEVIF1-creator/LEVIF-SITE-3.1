import unittest
from components import capacity_ratio,process_rows,catalogue_cards,make_draft,make_contract
class ComponentTests(unittest.TestCase):
    def test_capacity(self):
        self.assertEqual(capacity_ratio(80,100),.8)
        for x,y in [(1,0),(-1,1),(float('nan'),1)]:
            with self.assertRaises(ValueError):capacity_ratio(x,y)
    def test_rows(self):
        self.assertIn('error',process_rows([{'asset':'a','measured':1,'rated':0}])[0])
    def test_html(self):
        self.assertNotIn('<script>',catalogue_cards([{'name':'<script>','category':'"','description':'&'}]))
    def test_make(self):
        self.assertEqual(len(make_draft()['flow']),2)
        self.assertEqual(make_contract()['status'],'draft_not_import_validated')
