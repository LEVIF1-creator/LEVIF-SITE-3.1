import unittest,tempfile,zipfile,io
from pathlib import Path
from factory import inventory,plan,stage,sha
class FactoryTests(unittest.TestCase):
 def test_inventory_and_stage(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);src=r/'src';src.mkdir();lib=r/'lib';lib.mkdir();(lib/'index.html').write_text('<html>reference</html>')
   b=io.BytesIO()
   with zipfile.ZipFile(b,'w') as z:z.writestr('index.html','<html>original</html>')
   with zipfile.ZipFile(src/'lot.zip','w') as z:z.writestr('site.zip',b.getvalue())
   before=sha((src/'lot.zip').read_bytes());rows=inventory(src);self.assertEqual(len(rows),1)
   plan(rows,{'site':'index.html'});stage(src,r/'out',rows,lib)
   self.assertEqual(rows[0]['status'],'staged_reference_not_migrated');self.assertEqual(before,sha((src/'lot.zip').read_bytes()))
 def test_duplicate(self):
  rows=[dict(key='a',html_sha='1'),dict(key='b',html_sha='1')]
  self.assertTrue(all(x['status']=='duplicate_review' for x in plan(rows,{})))
if __name__=='__main__':unittest.main()
