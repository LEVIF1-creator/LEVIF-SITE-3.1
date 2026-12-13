import tempfile, unittest
from pathlib import Path
from bootstrap import bootstrap, review, classify, canonical
class Tests(unittest.TestCase):
    def test_import(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'registry.db'
            e=bootstrap(p)
            expected={'job':1203,'web':100,'product':86}
            self.assertEqual(dict(e.db.execute('SELECT kind,count(*) FROM reservations GROUP BY kind')),expected)
            e.db.close()
            e=bootstrap(p)
            self.assertEqual(dict(e.db.execute('SELECT kind,count(*) FROM reservations GROUP BY kind')),expected)
            e.db.close()
    def test_collision(self):
        with tempfile.TemporaryDirectory() as d:
            e=bootstrap(Path(d)/'registry.db')
            self.assertEqual(review(e,'job','Gestion e-commerce')['status'],'collision_review')
            self.assertEqual(review(e,'job',"responsable d'atelier finissage cuir")['status'],'collision_review')
            e.db.close()
    def test_classification(self):
        self.assertIn('industrie',classify('atelier fabrication'))
        self.assertEqual(canonical('Développeur logiciel'),'programmeur logiciel')
    def test_queue(self):
        with tempfile.TemporaryDirectory() as d:
            e=bootstrap(Path(d)/'registry.db')
            e.enqueue('test',{'x':1})
            id,payload,token=e.claim()
            e.finish(id,token,'retry')
            id,payload,token=e.claim()
            e.finish(id,token)
            self.assertIsNone(e.claim())
            e.db.close()
if __name__=='__main__':unittest.main()
