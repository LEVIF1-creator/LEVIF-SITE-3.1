import subprocess,sys,json,tempfile,shutil
from pathlib import Path
def build(output):
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as d:
        subprocess.run([sys.executable,str(Path(__file__).with_name("apps_205_240.py")),d],check=True,timeout=300,env={**__import__('os').environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'})
        p=Path(d)
        rows=json.loads((p/"manifest.json").read_text(encoding="utf8"))
        for f in p.glob("*.zip"):
            tmp=output/(f.name+".tmp");shutil.copyfile(f,tmp);tmp.replace(output/f.name)
        shutil.copyfile(p/"manifest.json",output/"manifest.json")
        return {"candidates":len(rows),"status":"fixture_tests_passed_pending_business_validation"}
