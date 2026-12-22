"""Execute supported contracts only; no synthetic products or commercial approval."""
import hashlib,tempfile,zipfile,os,shutil
from pathlib import Path
import build_utilities,titan_queue

def run(db,state,inspect,privacy_gate,limit=10,workers=1,should_continue=lambda:True):
    """Bounded workers inside the existing factory; SQLite stays on the owner thread."""
    from concurrent.futures import ThreadPoolExecutor
    state=Path(state)
    output=state/"output"/"utilities"
    output.mkdir(parents=True,exist_ok=True)
    contracts={}
    for sku,spec in build_utilities.PROGRAMS.items():
        h,c,f,e,body=spec
        version=hashlib.sha256(build_utilities.source(h,c,body).encode()).hexdigest()
        contracts[version]=(sku,spec)
    def member_hashes(path):
        inspect(path)
        with zipfile.ZipFile(path) as z:
            privacy_gate(z)
            names=z.namelist()
            if len(names)!=len(set(n.casefold() for n in names)):raise ValueError("duplicate paths")
            return {n:hashlib.sha256(z.read(n)).hexdigest() for n in names}
    def build_task(task):
        try:
            spec=task["spec"]
            if spec["generator"]!="utility":raise ValueError("unsupported generator")
            sku,definition=contracts[spec["generator_version"]]
            with tempfile.TemporaryDirectory(dir=state) as d:
                stage=Path(d)
                build_utilities.build_one(stage,sku,definition)
                archive=stage/(sku+".zip")
                expected=member_hashes(archive)
                dest=output/archive.name
                if dest.is_symlink():raise ValueError("unsafe destination")
                if not dest.exists():
                    with tempfile.TemporaryDirectory(dir=output) as pending:
                        staged=Path(pending)/archive.name
                        shutil.copyfile(archive,staged)
                        if member_hashes(staged)!=expected:raise ValueError("staging changed")
                        try:os.link(staged,dest)
                        except FileExistsError:pass
                if dest.is_symlink() or member_hashes(dest)!=expected:raise ValueError("existing version differs")
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
            return digest,None
        except Exception as exc:
            return None,type(exc).__name__
    results=[]
    workers=max(1,min(3,int(workers),os.cpu_count() or 1))
    budget=max(1,min(100,int(limit)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while len(results)<budget and should_continue():
            if shutil.disk_usage(state).free<2*1024**3:break
            tasks=titan_queue.claim(db,min(workers,budget-len(results)))
            if not tasks:break
            # At most one short wave is in flight. All claimed work has a lease.
            for task,(digest,error) in zip(tasks,pool.map(build_task,tasks)):
                accepted=titan_queue.finish(db,task["id"],task["lease_token"],digest,error,retry_delay=300)
                results.append({"id":task["id"],"built":bool(digest and accepted),"error":error})
    return results

def run_experimental(db,state,inspect,privacy_gate,limit=5):
    """Build prototypes outside public output, with persistent per-contract results."""
    import titan_innovation,time
    root=Path(state)/"experimental"
    root.mkdir(parents=True,exist_ok=True)
    db.execute("CREATE TABLE IF NOT EXISTS experimental_builds(sku TEXT PRIMARY KEY,digest TEXT NOT NULL)")
    db.commit()
    results=[]
    for sku,definition in titan_innovation.experimental_programs(db,limit=100).items():
        if len(results)>=limit:break
        if db.execute("SELECT 1 FROM experimental_builds WHERE sku=?",(sku,)).fetchone():continue
        try:
            with tempfile.TemporaryDirectory(dir=root) as d:
                stage=Path(d)
                build_utilities.build_one(stage,sku,definition)
                archive=stage/(sku+".zip")
                inspect(archive)
                with zipfile.ZipFile(archive) as z:privacy_gate(z)
                dest=root/archive.name
                if not dest.exists():os.link(archive,dest)
                with zipfile.ZipFile(dest) as z:
                    privacy_gate(z)
                    with zipfile.ZipFile(archive) as a:
                        if sorted(z.namelist())!=sorted(a.namelist()) or any(z.read(n)!=a.read(n) for n in a.namelist()):raise ValueError("archive conflict")
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
                with db:
                    db.execute("INSERT OR IGNORE INTO experimental_builds VALUES(?,?)",(sku,digest))
                    db.execute("DELETE FROM experimental_retry WHERE sku=?",(sku,))
            results.append({"sku":sku,"built":True})
        except Exception as e:
            old=db.execute("SELECT attempts FROM experimental_retry WHERE sku=?",(sku,)).fetchone()
            attempts=(old[0] if old else 0)+1
            with db:
                db.execute("INSERT OR REPLACE INTO experimental_retry VALUES(?,?,?,?)",(sku,attempts,time.time()+min(3600,60*2**attempts),type(e).__name__))
            results.append({"sku":sku,"built":False,"error":type(e).__name__,"attempts":attempts})
    return results
