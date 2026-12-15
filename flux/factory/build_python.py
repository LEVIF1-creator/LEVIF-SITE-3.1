"""Package one real receivables application, not thousands of duplicate SKUs."""
import argparse, hashlib, json, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def build(output):
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        shutil.copyfile(ROOT/"flux/industrial/python/lots20001-32020.py",p/"engine.py")
        rows=[{"id":"A","facture":10000,"paye":4000,"jours":45},{"id":"B","facture":2000,"paye":2500,"jours":0}]
        (p/"example.json").write_text(json.dumps(rows),encoding="utf8")
        expected={"impayes":6000,"surpaiements":500,"balance-agee":6000,"factures-ouvertes":["A"],"factures-soldees":["B"],"solde-net":5500,"paiements-partiels":["A"]}
        for mode,value in expected.items():
            r=subprocess.run([sys.executable,str(p/"engine.py"),mode,str(p/"example.json")],capture_output=True,text=True,check=True,timeout=20)
            if json.loads(r.stdout)["resultat"]!=value:raise ValueError(mode)
        (p/"START.bat").write_text('@echo off\ncd /d "%~dp0"\npy -3 engine.py impayes example.json\npause\n',encoding="ascii")
        (p/"README.txt").write_text("LEVIF FLUX - Analyse des creances. Python 3.11+. Montants en centimes. Exemple fourni. CLI: python engine.py MODE fichier.json. Modes testes: "+", ".join(expected)+". Qualification commerciale non acquise.",encoding="utf8")
        dest=output/"FLUX-PY-CREANCES-001.zip"
        tmp=dest.with_suffix(".tmp")
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
            for f in sorted(p.iterdir()):z.write(f,f.name)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip():raise ValueError("CRC")
        tmp.replace(dest)
        return {"sku":"FLUX-PY-CREANCES-001","tests":len(expected),"sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),"status":"functional_candidate"}
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("output",type=Path);print(json.dumps(build(a.parse_args().output)))
