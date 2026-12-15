"""LEVIF FLUX TITAN Factory — local supervisor, conservative qualification."""
import argparse, concurrent.futures, hashlib, json, os, sqlite3, subprocess, sys, time, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
STATE=Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"LEVIF"/"TITAN"
def discover():
    return sorted((ROOT/"flux"/"telechargements"/"packs").glob("*.zip"))
def inspect(p):
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if any(Path(n).is_absolute() or ".." in Path(n).parts or "\\" in n or ":" in n for n in names): raise ValueError("unsafe archive")
        if sum(i.file_size for i in z.infolist())>100_000_000: raise ValueError("archive too large")
        if z.testzip(): raise ValueError("CRC failure")
        return {"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"files":len(names),"python":sum(n.endswith(".py") for n in names),"status":"archive_checked_not_runtime_qualified"}
def cycle():
    STATE.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(STATE/"factory.db") as db:
        db.execute("create table if not exists inventory(path text primary key, report text, updated real)")
        paths=discover()+sorted((STATE/"output").rglob("*.zip"))
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            jobs={pool.submit(inspect,p):p for p in paths}
            for job in concurrent.futures.as_completed(jobs):
                p=jobs[job]
                try: report=job.result()
                except Exception as e: report={"status":"rejected","error":str(e)}
                db.execute("insert or replace into inventory values(?,?,?)",(str(p),json.dumps(report),time.time()))
        db.commit()
        rows=db.execute("select path,report from inventory").fetchall()
    result={"discovered":len(paths),"inventory":[{"path":p,**json.loads(r)} for p,r in rows],"commercially_qualified":0}
    tmp=STATE/"report.tmp";tmp.write_text(json.dumps(result,indent=2),encoding="utf8");tmp.replace(STATE/"report.json")
    print(json.dumps(result,indent=2),flush=True)
def manufacture():
    import build_python, build_web, build_make, build_apps
    STATE.mkdir(parents=True,exist_ok=True)
    results={}
    for name,builder in (("python",build_python.build),("web",build_web.build),("make",build_make.build),("apps",build_apps.build)):
        try:
            results[name]={"status":"completed","result":builder(STATE/"output"/name)}
        except Exception as e:
            results[name]={"status":"failed","error":str(e)}
    tmp=STATE/"production.tmp"
    tmp.write_text(json.dumps(results,indent=2),encoding="utf8")
    tmp.replace(STATE/"production.json")
    print(json.dumps(results,indent=2),flush=True)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--watch",action="store_true");parser.add_argument("--build",action="store_true");args=parser.parse_args()
    while True:
        if args.build: manufacture()
        cycle()
        if not args.watch: break
        time.sleep(300)
if __name__=="__main__":main()
