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

    def test_pipeline_all_topologies_independent_oracle(self):
        import itertools,random
        from titan_intelligence import compile_pipeline,pipeline_reference,PIPELINE_ORDER
        rng=random.Random(741)
        rows=[(str(n),str(n%4),rng.randrange(10),5) for n in range(24)]
        rows.append(rows[0])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for mask in itertools.product((False,True),repeat=4):
                stages=[s for s in PIPELINE_ORDER if s=="aggregate" or mask[("unique","share","alert","rank").index(s)]]
                if not any(s in stages for s in ("unique","share","rank")):continue
                with self.subTest(stages=stages):
                    h,c,_,_,body=compile_pipeline({"stages":stages})
                    (root/"app.py").write_text(source(h,c,body),encoding="utf8")
                    (root/"input.csv").write_text(h+"\n"+"".join(",".join(map(str,row))+"\n" for row in reversed(rows)),encoding="utf8")
                    dest=root/"result.csv"
                    subprocess.run([sys.executable,str(root/"app.py"),str(root/"input.csv"),str(dest)],check=True,timeout=20,capture_output=True)
                    with dest.open(encoding="utf8",newline="") as file:self.assertEqual(list(csv.reader(file)),[c.split(",")]+pipeline_reference(stages,rows))
                    dest.unlink()

    def test_pipeline_rejects_noncanonical_and_conflicting_rows(self):
        from titan_intelligence import compile_pipeline
        for stages in (["aggregate"],["rank","aggregate"],["aggregate","rank","rank"],["aggregate","exec"],["aggregate","alert"]):
            with self.assertRaises(ValueError):compile_pipeline({"stages":stages})
        h,c,_,_,body=compile_pipeline({"stages":["unique","aggregate","rank"]})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"app.py").write_text(source(h,c,body),encoding="utf8")
            (root/"input.csv").write_text(h+"\nA,G,1,5\nA,G,2,5\n",encoding="utf8")
            dest=root/"result.csv"
            p=subprocess.run([sys.executable,str(root/"app.py"),str(root/"input.csv"),str(dest)],timeout=20,capture_output=True)
            self.assertNotEqual(p.returncode,0)
            self.assertFalse(dest.exists())

    def test_audit_exact_output_and_canonical_identity(self):
        from titan_intelligence import compile_audit
        from build_utilities import build_one
        checks=["required","numeric_range","date_order","reference_match","unique"]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            h,c,fixture,expected,body=compile_audit({"checks":checks})
            self.assertEqual(expected,[["B","required"],["B","numeric_range"],["B","date_order"],["B","reference_match"],["A","unique"],["C","numeric_range"],["C","reference_match"]])
            self.assertEqual(build_one(root,"TEST-AUDIT",(h,c,fixture,expected,body))["tests"],6)
        for invalid in (["required"],["unique","required"],["required","required"],["required","exec"]):
            with self.assertRaises(ValueError):compile_audit({"checks":invalid})

    def test_static_engine_matches_python_fixtures(self):
        import build_web,shutil,zipfile
        if not shutil.which("node"):self.skipTest("Node runtime unavailable")
        contracts=[dict(kind="rule",identifier="record",actual="units",threshold="limit",operator=op) for op in ("gt","lt","ge","le","eq")]
        contracts.extend([dict(kind="audit",checks=["required","numeric_range","date_order","reference_match","unique"]),
                          dict(kind="pipeline",stages=["unique","aggregate","share","alert","rank"])])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,contract in enumerate(contracts):
                with self.subTest(contract=contract):
                    path=root/("site-"+str(i)+".zip")
                    with zipfile.ZipFile(path,"w") as z:
                        for name,data in build_web.site_members("FLUX-PY-TEST",contract).items():z.writestr(name,data)
                    self.assertEqual(len(build_web.verify_site(path,"FLUX-PY-TEST",contract)),9)
                    with zipfile.ZipFile(path,"a") as z:z.writestr("unexpected.js","throw Error('not trusted')")
                    with self.assertRaises(ValueError):build_web.verify_site(path,"FLUX-PY-TEST",contract)

if __name__=="__main__":unittest.main()
