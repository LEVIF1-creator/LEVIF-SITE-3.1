"""LEVIF FLUX TITAN Factory — local supervisor, conservative qualification."""
import argparse, concurrent.futures, hashlib, json, os, sqlite3, subprocess, sys, time, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
STATE=Path(os.environ.get("FLUX_TITAN_DATA",str(ROOT/"TITAN-DATA")))
def discover():
    return sorted((ROOT/"flux"/"telechargements"/"packs").glob("*.zip"))
def inspect(p):
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if any(Path(n).is_absolute() or ".." in Path(n).parts or "\\" in n or ":" in n for n in names): raise ValueError("unsafe archive")
        if sum(i.file_size for i in z.infolist())>100_000_000: raise ValueError("archive too large")
        if z.testzip(): raise ValueError("CRC failure")
        return {"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"files":len(names),"python":sum(n.endswith(".py") for n in names),"status":"archive_checked_not_runtime_qualified"}
def quality(p):
    report=inspect(p)
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        import ast, stat
        if len(names)!=len(set(n.casefold() for n in names)): raise ValueError("duplicate archive paths")
        if any(stat.S_ISLNK(i.external_attr>>16) for i in z.infolist()): raise ValueError("symlink in archive")
        for n in names:
            if n.endswith(".py"): ast.parse(z.read(n),filename=n)
        docs=any(Path(n).name.lower().startswith(("readme","guide")) for n in names)
        launcher=any(Path(n).name.lower()=="start.bat" for n in names)
        report.update({"documentation":docs,"windows_launcher":launcher,"syntax_checked":True})
        if p.parent.name=="utilities" and {"app.py","example.csv","README.txt","START.bat"}.issubset(names):
            # Run only locally manufactured utility code matching the current approved generator.
            import build_utilities, tempfile, csv
            spec=build_utilities.PROGRAMS.get(p.stem)
            if spec:
                header,columns,fixture,expected,body=spec
                code=build_utilities.source(header,columns,body)
                if z.read("app.py")==code.encode("utf8") and z.read("example.csv")==(header+"\n"+fixture).encode("utf8"):
                    with tempfile.TemporaryDirectory(dir=STATE) as d:
                        root=Path(d)
                        (root/"app.py").write_bytes(z.read("app.py"))
                        (root/"example.csv").write_bytes(z.read("example.csv"))
                        start=time.perf_counter()
                        subprocess.run([sys.executable,"-I",str(root/"app.py"),str(root/"example.csv"),str(root/"result.csv")],cwd=root,check=True,timeout=20,capture_output=True)
                        with (root/"result.csv").open(encoding="utf8",newline="") as f:
                            if list(csv.reader(f))!=[columns.split(",")]+expected: raise ValueError("acceptance mismatch")
                        report.update({"runtime_fixture_passed":True,"runtime_ms":round((time.perf_counter()-start)*1000),"status":"functional_candidate_business_review_required"})
    return report
def cycle():
    STATE.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(STATE/"factory.db") as db:
        db.execute("create table if not exists inventory(path text primary key, report text, updated real)")
        paths=discover()+sorted((STATE/"output").rglob("*.zip"))
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            jobs={pool.submit(quality,p):p for p in paths}
            for job in concurrent.futures.as_completed(jobs):
                p=jobs[job]
                try: report=job.result()
                except Exception as e: report={"status":"rejected","error":str(e)}
                db.execute("insert or replace into inventory values(?,?,?)",(str(p),json.dumps(report),time.time()))
        db.commit()
        rows=db.execute("select path,report from inventory").fetchall()
        rows=[(p,r) for p,r in rows if Path(p).is_file()]
    result={"discovered":len(paths),"inventory":[{"path":p,**json.loads(r)} for p,r in rows],"functional_candidates":sum(json.loads(r).get("runtime_fixture_passed",False) for p,r in rows),"commercially_qualified":0}
    tmp=STATE/"report.tmp";tmp.write_text(json.dumps(result,indent=2),encoding="utf8");tmp.replace(STATE/"report.json")
    registry={}
    for entry in result["inventory"]:
        digest=entry.get("sha256")
        if not digest: continue
        sku=Path(entry["path"]).stem
        record=registry.setdefault(sku,{"sku":sku,"brand":"LEVIF FLUX","variants":{},"sale_enabled":False})
        record["variants"][digest]={"sha256":digest,"status":entry["status"],"runtime_fixture_passed":entry.get("runtime_fixture_passed",False),"documentation":entry.get("documentation",False),"bytes":Path(entry["path"]).stat().st_size}
    for record in registry.values():
        variants=list(record["variants"].values())
        record["status"]="version_conflict" if len(variants)>1 else variants[0]["status"]
        record["variants"]=variants
    catalog={"schema":1,"generated_at":time.time(),"unique_skus":len(registry),"unique_archives":len({v["sha256"] for r in registry.values() for v in r["variants"]}),"commercially_qualified":0,"products":sorted(registry.values(),key=lambda r:r["sku"])}
    tmp=STATE/"catalog-candidates.tmp"
    tmp.write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(STATE/"catalog-candidates.json")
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
def progressive():
    """Run changed builder inputs once; stage output before additive promotion."""
    import tempfile, shutil
    STATE.mkdir(parents=True,exist_ok=True)
    sources={
        "utilities": [Path(__file__).with_name("build_utilities.py")],
        "python": [ROOT/"flux/industrial/python", Path(__file__).with_name("build_python.py")],
        "web": [ROOT/"flux/web-library", Path(__file__).with_name("build_web.py")],
        "make": [ROOT/"flux", Path(__file__).with_name("build_make.py")],
        "apps": [Path(__file__).with_name("apps_205_240.py"),Path(__file__).with_name("build_apps.py")],
    }
    import importlib
    with sqlite3.connect(STATE/"factory.db",timeout=30) as db:
        db.execute("create table if not exists production_jobs (family text, fingerprint text, status text, detail text, primary key(family,fingerprint))")
        for family, roots in sources.items():
            h=hashlib.sha256()
            for root in roots:
                files=[root] if root.is_file() else sorted(root.rglob("*"))
                for p in files:
                    if not p.is_file() or p.suffix.lower() not in (".py",".json",".html",".css",".js"): continue
                    if family=="make" and p!=roots[-1] and "blueprint" not in p.name.lower(): continue
                    h.update(str(p.relative_to(ROOT)).encode("utf8"))
                    h.update(hashlib.sha256(p.read_bytes()).digest())
            fingerprint=h.hexdigest()
            if db.execute("select 1 from production_jobs where family=? and fingerprint=? and status='completed'",(family,fingerprint)).fetchone(): continue
            try:
                with tempfile.TemporaryDirectory(dir=STATE) as d:
                    stage=Path(d)
                    result=importlib.import_module("build_"+family).build(stage)
                    archives=sorted(stage.rglob("*.zip"))
                    for p in archives: inspect(p)
                    added=0
                    for p in archives:
                        dest=STATE/"output"/family/p.relative_to(stage)
                        dest.parent.mkdir(parents=True,exist_ok=True)
                        if dest.exists():
                            # Existing SKUs are immutable; changed versions require explicit review.
                            continue
                        tmp=dest.with_suffix(".pending")
                        shutil.copyfile(p,tmp)
                        tmp.replace(dest)
                        added+=1
                    detail={"result":result,"archives":len(archives),"added":added}
                status="completed"
            except Exception as e:
                status="failed";detail={"error":str(e)}
            db.execute("insert or replace into production_jobs values(?,?,?,?)",(family,fingerprint,status,json.dumps(detail)))
            db.commit()
            print(json.dumps({"family":family,"status":status,**detail}),flush=True)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--watch",action="store_true");parser.add_argument("--build",action="store_true");parser.add_argument("--progressive",action="store_true");args=parser.parse_args()
    while True:
        if args.progressive: progressive()
        elif args.build: manufacture()
        cycle()
        if not args.watch: break
        time.sleep(300)
if __name__=="__main__":main()
