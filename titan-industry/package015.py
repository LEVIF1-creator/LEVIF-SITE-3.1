import json,zipfile,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    specs=[('textile-balance','textile_balance(**data)',{'received':100,'reusable':50,'recycled':40,'rejected':10}),('scientific-loan','loan_conflicts(**data)',{'request':{'asset':'M1','start':'2026-12-13','end':'2026-12-15'},'loans':[]})]
    manifest=[]
    for name,call,sample in specs:
        path=out/(name+'.zip')
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            z.write(ROOT/'workflows014.py','workflows014.py')
            z.writestr('main.py','import json,sys\nfrom workflows014 import *\nwith open(sys.argv[1],encoding="utf-8") as f:data=json.load(f)\nprint(json.dumps('+call+'))\n')
            z.writestr('sample.json',json.dumps(sample,indent=2))
            z.writestr('README.md','Python 3.12, aucune dépendance externe. Extraire puis exécuter python main.py sample.json. Modifier les données JSON selon cet exemple. Résultats indicatifs, aucune réservation réelle ni transmission.')
            z.writestr('START.bat','@echo off\ncd /d "%~dp0"\npython main.py sample.json\npause\n')
        with zipfile.ZipFile(path) as z:assert z.testzip() is None
        manifest.append({'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':build(sys.argv[1])
