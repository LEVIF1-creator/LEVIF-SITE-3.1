import unittest,tempfile,zipfile
from pathlib import Path
from factory import inspect
class Tests(unittest.TestCase):
 def test_valid(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"test.zip"
   with zipfile.ZipFile(p,"w") as z:z.writestr("main.py","print(1)")
   self.assertEqual(inspect(p)["python"],1)
 def test_traversal(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"test.zip"
   with zipfile.ZipFile(p,"w") as z:z.writestr("../bad","bad")
   with self.assertRaises(ValueError):inspect(p)
if __name__=="__main__":unittest.main()
