import unittest,tempfile,csv,subprocess,sys
from pathlib import Path
from titan_intelligence import compile_rule
from build_utilities import source

class CompilerTests(unittest.TestCase):
    def test_boundaries(self):
        expected={"gt":["B"],"lt":["C"],"ge":["A","B"],"le":["A","C"],"eq":["A"]}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for op,ids in expected.items():
                with self.subTest(op=op):
                    h,c,_,_,body=compile_rule(dict(identifier="item",actual="actual",threshold="limit",operator=op))
                    (root/"app.py").write_text(source(h,c,body),encoding="utf8")
                    (root/"input.csv").write_text(h+"\nA,5,5\nB,6,5\nC,4,5\n",encoding="utf8")
                    dest=root/(op+".csv")
                    subprocess.run([sys.executable,str(root/"app.py"),str(root/"input.csv"),str(dest)],check=True,timeout=20,capture_output=True)
                    with dest.open(encoding="utf8",newline="") as f:self.assertEqual([r["item"] for r in csv.DictReader(f)],ids)
    def test_reject_injection(self):
        with self.assertRaises(ValueError):compile_rule(dict(identifier="x;bad()",actual="a",threshold="b",operator="gt"))
    def test_reject_operator(self):
        with self.assertRaises(ValueError):compile_rule(dict(identifier="x",actual="a",threshold="b",operator="exec"))
if __name__=="__main__":unittest.main()
