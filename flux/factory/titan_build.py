"""Execute supported contracts only; no synthetic products or commercial approval."""
import hashlib,tempfile,zipfile,os,shutil
from pathlib import Path
import build_utilities,titan_queue
import standalone_format as standalone
import format_registry as formats

def reconcile_built(db,state,contracts,inspect,privacy_gate,limit=50,standalone_contracts=None):
    """Repair missing exact ZIPs from existing staging; never replace a different version."""
    import json,re
    from collections import Counter
    state=Path(state).resolve()
    utility_output=state/"output"/"utilities"
    standalone_contracts=standalone_contracts or {}
    from factory_control import private_staging_root
    try:backup=private_staging_root(state,Path(__file__).resolve().parents[2])[0]/"objects"
    except (OSError,ValueError):backup=None
    db.execute("CREATE TABLE IF NOT EXISTS artifact_recovery_cursor(slot INTEGER PRIMARY KEY,last_id TEXT NOT NULL)")
    row=db.execute("SELECT last_id FROM artifact_recovery_cursor WHERE slot=1").fetchone()
    cursor=row[0] if row else ""
    rows=db.execute("""SELECT id,spec,artifact_sha256 FROM titan_tasks
      WHERE id>? AND (state='built' OR (state='review' AND error IN
      ('archive_missing','archive_conflict','archive_recovery_deferred')))
      ORDER BY id LIMIT ?""",(cursor,max(1,min(100,int(limit))))).fetchall()
    counts=Counter()
    def exact(path,key):
        if path.is_symlink() or path.resolve()!=path or not path.is_file():
            return False
        with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()==key
    for task_id, raw, key in rows:
        try:
            spec=json.loads(raw)
            format_module=None
            if spec.get("generator")=="utility" and spec.get("generator_version") in contracts:
                sku,_=contracts[spec["generator_version"]]
                output=utility_output
            elif (format_module:=formats.module_for_task(spec)) and spec.get("generator_version") in standalone_contracts:
                sku=standalone_contracts[spec["generator_version"]];output=state/"output"/format_module.DIRECTORY
            else:
                counts["unsupported_version"]+=1
                continue
            if not isinstance(key,str) or not re.fullmatch(r"[a-f0-9]{64}",key) or not re.fullmatch(r"FLUX-[A-Z0-9-]{1,180}",sku):
                counts["invalid_identity"]+=1
                continue
            dest=output/(sku+".zip")
            source=backup/(key+".zip") if backup is not None else None
            error=None
            try:
                if output.resolve()!=output or dest.is_symlink():
                    error="archive_conflict"
                elif dest.exists():
                    if not exact(dest,key):error="archive_conflict"
                    else:counts["verified"]+=1
                elif backup is None or backup.resolve()!=backup or not exact(source,key):
                    if format_module is not None and shutil.which("node"):
                        # Deterministic reconstruction is safe only when the exact
                        # immutable previously recorded SHA is reproduced. It is
                        # never a new product and never replaces an existing ZIP.
                        output.mkdir(parents=True,exist_ok=True)
                        with tempfile.TemporaryDirectory(dir=output) as d:
                            staged=format_module.build(Path(d),sku);format_module.verify(staged)
                            if exact(staged,key):
                                inspect(staged)
                                with zipfile.ZipFile(staged) as z:privacy_gate(z)
                                try:os.link(staged,dest)
                                except FileExistsError:pass
                        if exact(dest,key):counts["restored"]+=1
                        else:error="archive_conflict" if dest.exists() else "archive_missing"
                    else:error="archive_missing"
                else:
                    output.mkdir(parents=True,exist_ok=True)
                    with tempfile.TemporaryDirectory(dir=output) as d:
                        staged=Path(d)/dest.name
                        shutil.copyfile(source,staged)
                        if not exact(staged,key):raise ValueError("backup changed")
                        inspect(staged)
                        with zipfile.ZipFile(staged) as z:privacy_gate(z)
                        try:os.link(staged,dest)
                        except FileExistsError:pass
                    if exact(dest,key):counts["restored"]+=1
                    else:error="archive_conflict"
            except (OSError,ValueError,RuntimeError,zipfile.BadZipFile):
                error="archive_recovery_deferred"
            if error:counts[error]+=1
            with db:
                db.execute("""UPDATE titan_tasks SET state=?,error=?
                  WHERE id=? AND artifact_sha256=? AND (state='built' OR
                  (state='review' AND error IN ('archive_missing','archive_conflict','archive_recovery_deferred')))""",
                  ("review" if error else "built",error,task_id,key))
        except (ValueError,TypeError,KeyError):
            counts["invalid_identity"]+=1
    with db:
        db.execute("INSERT OR REPLACE INTO artifact_recovery_cursor VALUES(1,?)",(rows[-1][0] if rows else "",))
    return {"checked":len(rows),"counts":dict(counts)}

def run(db,state,inspect,privacy_gate,limit=10,workers=1,should_continue=lambda:True,app_enabled=lambda:True,web_enabled=lambda:True,diagnostics=None):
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
    # Reconcile a bounded window before claiming further production tasks.
    # This never creates a different ZIP for an existing immutable identity.
    from factory_control import atomic_json
    import time
    standalone_contracts=formats.approved_contracts(db)
    def format_enabled(m):
        return app_enabled() if m.GENERATOR=="standalone_app" else web_enabled()
    recovery_contracts={version:sku for version,sku in standalone_contracts.items() if format_enabled(formats.module_for_sku(sku))}
    recovery=reconcile_built(db,state,contracts,inspect,privacy_gate,standalone_contracts=recovery_contracts)
    atomic_json(state/"artifact-recovery.json",{"updated_at":time.time(),**recovery})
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
            if spec["generator"] in formats.GENERATORS:
                format_module=formats.module_for_task(spec)
                if format_module is None or spec["generator_version"] not in standalone_contracts:raise ValueError("unapproved standalone contract")
                sku=standalone_contracts[spec["generator_version"]]
                app_output=state.resolve()/"output"/format_module.DIRECTORY
                if app_output.resolve()!=app_output:raise ValueError("unsafe application directory")
                app_output.mkdir(parents=True,exist_ok=True)
                with tempfile.TemporaryDirectory(dir=state) as d:
                    archive=format_module.build(Path(d),sku);format_module.verify(archive)
                    expected=member_hashes(archive);dest=app_output/archive.name
                    if dest.is_symlink():raise ValueError("unsafe destination")
                    if not dest.exists():
                        with tempfile.TemporaryDirectory(dir=app_output) as pending:
                            staged=Path(pending)/archive.name;shutil.copyfile(archive,staged)
                            if member_hashes(staged)!=expected:raise ValueError("staging changed")
                            try:os.link(staged,dest)
                            except FileExistsError:pass
                    if dest.is_symlink() or member_hashes(dest)!=expected:raise ValueError("existing application version differs")
                    digest=hashlib.sha256(dest.read_bytes()).hexdigest()
                return digest,None
            if spec["generator"]!="utility":raise ValueError("unsupported generator")
            sku,definition=contracts[spec["generator_version"]]
            with tempfile.TemporaryDirectory(dir=state) as d:
                stage=Path(d)
                build_utilities.build_one(stage,sku,definition,enhanced_launcher=True,generic_safety=True)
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
                if dest.is_symlink():raise ValueError("unsafe destination")
                actual=member_hashes(dest)
                if actual!=expected:
                    # An interrupted build may already have the exact earlier
                    # package format. Validate that format against the *same*
                    # approved source and fixture, never replace its ZIP or
                    # accept a merely similar app.py. Curated guides unchanged.
                    if not sku.startswith("FLUX-PY-INNOV-"):raise ValueError("existing version differs")
                    with tempfile.TemporaryDirectory(dir=state) as old_stage:
                        prior=Path(old_stage)
                        # Exact V113 launcher package first, then pre-V113 package.
                        build_utilities.build_one(prior,sku,definition,enhanced_launcher=True)
                        if actual!=member_hashes(prior/(sku+".zip")):
                            build_utilities.build_one(prior,sku,definition)
                            if actual!=member_hashes(prior/(sku+".zip")):raise ValueError("existing version differs")
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
            return digest,None
        except Exception as exc:
            return None,type(exc).__name__
    results=[]
    def exclusions():
        enabled_node=bool(shutil.which("node"))
        return tuple(m.GENERATOR for m in formats.MODULES.values()
                     if not enabled_node or m.version() not in standalone_contracts or not format_enabled(m))
    if diagnostics is not None:
        try:diagnostics.update(titan_queue.due_counts(db,exclusions()))
        except (ValueError,TypeError,titan_queue.sqlite3.Error):pass
        diagnostics["stop"]="budget"
    workers=max(1,min(3,int(workers),os.cpu_count() or 1))
    budget=max(1,min(100,int(limit)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while len(results)<budget and should_continue():
            if shutil.disk_usage(state).free<2*1024**3:
                if diagnostics is not None:diagnostics["stop"]="disk"
                break
            tasks=titan_queue.claim(db,min(workers,budget-len(results)),exclude_generators=exclusions(),thread_owned=True)
            if not tasks:
                if diagnostics is not None:diagnostics["stop"]="no_claim"
                break
            # At most one short wave is in flight. All claimed work has a lease.
            for task,(digest,error) in zip(tasks,pool.map(build_task,tasks)):
                accepted=titan_queue.finish(db,task["id"],task["lease_token"],digest,error,retry_delay=300)
                results.append({"id":task["id"],"built":bool(digest and accepted),"error":error})
    if diagnostics is not None:
        if len(results)<budget and diagnostics["stop"]=="budget":diagnostics["stop"]="gate"
        diagnostics.update(attempted=len(results),built=sum(r["built"] for r in results))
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
