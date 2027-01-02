"""Actual official crosswalk streams: context only, bounded, crash-safe, separate."""
import gzip,json,sqlite3,tempfile,unittest,shutil
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import titan_source_relations as r
ROOT=Path(__file__).resolve().parents[2]

class SourceRelations(unittest.TestCase):
 def test_entire_official_streams_and_provenance(self):
  # Full-stream coverage is tested without replaying hundreds of preceding
  # checkpoint positions on every startup selftest. Each admission remains bounded.
  with closing(sqlite3.connect(':memory:')) as db:
   r.init(db)
   counts={}
   for kind,(name,digest,total,field) in r.SOURCES.items():
    seen=set()
    with gzip.open(r.ROOT/name,'rb') as f:
     self.assertEqual(r.line(f)['counts'][field],total)
     while True:
      x=r.line(f)
      if x is None:break
      row=(r.validated_occupation if kind=='occupation' else r.validated_economic)(x)
      seen.add(row)
    self.assertEqual(len(seen),total)
    counts[kind]=len(seen)
   self.assertEqual(counts,{'occupation':4253,'economic':4564})
   self.assertEqual(r.metrics(db)['products_manufactured'],0)
 def test_native_import_reopen_and_independent_contexts(self):
  with tempfile.TemporaryDirectory() as d:
   dbpath=Path(d)/'state.sqlite'
   with closing(sqlite3.connect(dbpath)) as db:
    q=r.sync_next(db,ROOT,1);self.assertEqual(q['new_relations'],1);self.assertEqual(q['occupation_relations'],1)
   with closing(sqlite3.connect(dbpath)) as db:
    q=r.sync_next(db,ROOT,1);self.assertEqual(q['economic_relations'],1)
    before=q['processed'];q=r.sync_next(db,ROOT,32);self.assertEqual(q['processed']-before,32)
    self.assertEqual(q['occupations_merged'],0);self.assertEqual(q['website_needs_admitted'],0)
    rows=r.lookup_occupation(db,'11-1011.00');self.assertTrue(rows);self.assertTrue(all(x['automatically_equivalent'] is False for x in rows))
    uri=db.execute('SELECT uri FROM economic_context_relations LIMIT 1').fetchone()[0]
    self.assertTrue(all(x['website_need_inferred'] is False for x in r.lookup_economic(db,uri)))
    self.assertEqual(db.execute('PRAGMA quick_check').fetchone(),('ok',))
    self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name IN ('innovation_needs','discovery_needs','web_cpa_context')").fetchall())
 def test_bad_source_cannot_advance(self):
  with closing(sqlite3.connect(':memory:')) as db,tempfile.TemporaryDirectory() as d:
   filename=r.SOURCES['occupation'][0];file=Path(d)/filename;shutil.copyfile(r.ROOT/filename,file)
   r.sync(db,'occupation',1,d)
   with file.open('ab') as f:f.write(b'tamper')
   with self.assertRaises(ValueError):r.sync(db,'occupation',32,d)
   self.assertEqual(r.cursor(db,'occupation'),(1,0));self.assertEqual(db.execute('SELECT count(*) FROM historic_occupation_relations').fetchone()[0],1)
 def test_false_equivalence_or_demand_rejected(self):
  for kind,flag in [('occupation','automatically_equivalent'),('economic','website_requirement_inferred')]:
   with gzip.open(r.ROOT/r.SOURCES[kind][0],'rb') as f:r.line(f);x=r.line(f)
   x[flag]=True
   if kind=='economic':x['web_requirement_inferred']=True
   with self.assertRaises(ValueError):(r.validated_occupation if kind=='occupation' else r.validated_economic)(x)
 def test_cursor_transaction_rollback(self):
  with closing(sqlite3.connect(':memory:')) as db:
   r.sync(db,'occupation',1)
   original=r.validated_occupation;calls=0
   def invalid(x):
    nonlocal calls
    calls+=1
    if calls==2:raise ValueError('injected read fault')
    return original(x)
   with patch.object(r,'validated_occupation',side_effect=invalid):
    with self.assertRaises(ValueError):r.sync(db,'occupation',3)
   self.assertEqual(r.cursor(db,'occupation'),(1,0));self.assertEqual(db.execute('SELECT count(*) FROM historic_occupation_relations').fetchone()[0],1)
   r.sync(db,'occupation',3);self.assertEqual(r.cursor(db,'occupation'),(4,0));self.assertEqual(db.execute('PRAGMA quick_check').fetchone(),('ok',))
if __name__=='__main__':unittest.main()
