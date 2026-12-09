import hashlib,json,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def build(destination):
    subprocess.run([sys.executable,"-m","unittest","discover","-v"],cwd=ROOT,check=True)
    destination.mkdir(parents=True,exist_ok=True)
    for rule in range(1,21):
        sku=f"FLUX-D1438-{rule:02}"
        files={name:(ROOT/name).read_bytes() for name in ("rules.py","run.py")}
        files["START.bat"]=(f'@echo off\r\ncd /d "%~dp0"\r\npy -3 run.py --rule {rule} %*\r\n').encode()
        files["README.txt"]=(f"LEVIF PRODUCTION — {sku} — RC1\nPython 3.10+ requis.\nUsage: START.bat input.json report.json\nAnalyse locale sans modification des données sources.\nVersion de qualification, non commerciale.\n").encode("utf-8")
        files["manifest.json"]=json.dumps({"sku":sku,"version":"0.1.0-rc1","status":"qualification","sha256":{k:hashlib.sha256(v).hexdigest() for k,v in files.items()}},indent=2).encode()
        with zipfile.ZipFile(destination/f"{sku}-RC1.zip","x",compression=zipfile.ZIP_DEFLATED) as z:
            for name,data in sorted(files.items()):
                info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(info,data)
if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: build_packages.py PRIVATE_OUTPUT_DIRECTORY")
    build(Path(sys.argv[1]).resolve())
