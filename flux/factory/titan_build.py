"""Execute supported contracts only; no synthetic products or commercial approval."""
import hashlib,tempfile,zipfile,os,shutil
from pathlib import Path
import build_utilities,titan_queue

def run(db,state,inspect,privacy_gate,limit=10):
    state=Path(state)
    output=state/"output"/"utilities"
    output.mkdir(parents=True,exist_ok=True)
    contracts={}
    for sku,spec in build_utilities.PROGRAMS.items():
        h,c,f,e,b=spec
        version=hashlib.sha256(build_utilities.source(h,c,b).encode()).hexdigest()
        contracts[version]=(sku,spec)
    results=[]
    for task in titan_queue.claim(db,limit):
        digest=None
        error=None
        try:
            spec=task["spec"]
            if spec["generator"]!="utility":raise ValueError("unsupported generator")
            sku,definition=contracts[spec["generator_version"]]
            with tempfile.TemporaryDirectory(dir=state) as d:
                stage=Path(d)
                build_utilities.build_one(stage,sku,definition)
                archive=stage/(sku+".zip")
                inspect(archive)
                with zipfile.ZipFile(archive) as z:
                    privacy_gate(z)
                    expected={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
                dest=output/archive.name
                if dest.exists():
                    inspect(dest)
                    with zipfile.ZipFile(dest) as z:
                        privacy_gate(z)
                        names=z.namelist()
                        if len(names)!=len(set(n.casefold() for n in names)):raise ValueError("duplicate paths")
                        actual={n:hashlib.sha256(z.read(n)).hexdigest() for n in names}
                        if actual!=expected:raise ValueError("existing version differs")
                else:
                    # Stage on the destination volume, then publish without replacing.
                    with tempfile.TemporaryDirectory(dir=output) as pending:
                        staged=Path(pending)/archive.name
                        shutil.copyfile(archive,staged)
                        inspect(staged)
                        try: os.link(staged,dest)
                        except FileExistsError:raise ValueError("concurrent archive creation")
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
        except Exception as exc:
            error=type(exc).__name__
        accepted=titan_queue.finish(db,task["id"],task["lease_token"],digest,error)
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
