import sqlite3,tempfile,unittest,hashlib
from pathlib import Path
from contextlib import closing
import titan_web_source_registry as w
SOURCE=Path(__file__).resolve().parent/'sources'/'cpa22-fr-economic-context.jsonl.gz'
class SourceRegistry(unittest.TestCase):
    def test_exact_restart_all_rows_not_manufactured(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.db'
            with closing(sqlite3.connect(p)) as db:
                m=w.sync(db,SOURCE,10_000);self.assertEqual(m['processed'],32)
                self.assertEqual(m['manufactured_sites_from_source'],0)
            with closing(sqlite3.connect(p)) as db:
                steps=1
                while not m['complete']:
                    prior=m['processed'];m=w.sync(db,SOURCE);self.assertLessEqual(m['processed']-prior,32);steps+=1
                self.assertEqual(m['economic_context_rows'],5824)
                self.assertEqual(m['terminal_economic_contexts'],3354)
                self.assertEqual(m['admitted_site_requirements_from_source'],0)
                self.assertEqual(m['manufactured_sites_from_source'],0)
                self.assertEqual(w.sync(db,SOURCE),m)
                self.assertEqual(db.execute('SELECT count(*) FROM web_cpa_context WHERE status != \'context_only\'').fetchone()[0],0)
                self.assertEqual(db.execute("SELECT source_literal FROM web_cpa_context WHERE code='15.12'").fetchone()[0],'15.12.')
                self.assertEqual(steps,182)
    def test_tamper_no_new_cursor(self):
        with tempfile.TemporaryDirectory() as d,closing(sqlite3.connect(':memory:')) as db:
            p=Path(d)/'source.gz';p.write_bytes(SOURCE.read_bytes()+b'!')
            with self.assertRaises(ValueError):w.sync(db,p)
            self.assertEqual(w.metrics(db)['processed'],0)
    def test_bad_evidence_never_admitted(self):
        import gzip,json
        with gzip.open(SOURCE,'rb') as f:w.line(f);r=w.line(f)
        w.verify_row(r)
        for k,v in [('market_demand_verified',True),('source_scope','web_product'),('parent','C'),('source_code_literal','X')]:
            with self.assertRaises(ValueError):w.verify_row(dict(r,**{k:v}))
if __name__=='__main__':unittest.main()
