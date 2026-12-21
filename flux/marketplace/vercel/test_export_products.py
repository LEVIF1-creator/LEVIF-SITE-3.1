import json,sqlite3,tempfile,unittest,subprocess,sys
from pathlib import Path
from contextlib import closing
from export_products import export

class ExportProducts(unittest.TestCase):
    def test_exact_metadata_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"source.db"
            with closing(sqlite3.connect(source)) as db,db:
                db.executescript(Path(__file__).resolve().parents[1].joinpath("schema.sql").read_text())
                db.execute("INSERT INTO products VALUES(?,?,?,?,?,?,?,?,?)",("FLUX-TEST-1","Test","Description","Python","Métier","Simple",2900,"eur",0))
            before=source.read_bytes()
            rows=list(export(source))
            self.assertEqual(rows,[dict(sku="FLUX-TEST-1",title="Test",description="Description",family="Python",occupation="Métier",tier="Simple",price_cents=2900,currency="eur",published=False)])
            out=root/"products.jsonl"
            cmd=[sys.executable,str(Path(__file__).with_name("export_products.py")),str(source),str(out)]
            subprocess.run(cmd,check=True,capture_output=True)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")),rows[0])
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertEqual(source.read_bytes(),before)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")),rows[0])
if __name__=="__main__":unittest.main()
