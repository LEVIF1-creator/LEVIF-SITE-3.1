"""Dedicated FLUX CPython runtime; no LABIEO copies, global installs, registry or PATH edits."""
import hashlib,json,os,platform,re,shutil,subprocess,sys,tarfile,tempfile,time,urllib.request
from urllib.parse import urlparse
from pathlib import Path,PurePosixPath
from archive_key_windows import private_path
import factory_control as control

# Verified immutable upstream release asset checksums, published by Astral.
# https://github.com/astral-sh/python-build-standalone/releases/expanded_assets/20261215
VERSION="3.12.16"
RELEASE="20261215"
ASSETS={
 "x86_64":"51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da",
 "aarch64":"64477f2573a4acc1c61310ea50e5d02320da04c0529a61e1f93bc52325b53fcc",
 "i686":"166743f5891442984e7f75b00c7ff16672cece4de6290629bb2587a273a36007",
}
MAX_ARCHIVE=32*1024**2
MAX_EXPANDED=350*1024**2
MAX_MEMBERS=30000
RETRY=300
# Native lock/identity/recovery validated; runtime evidence still gates one safe cutover.
HEADLESS_MIGRATION_READY=True
CORE=("python.exe","pythonw.exe","python312.dll")
def architecture():
    v=(os.environ.get("PROCESSOR_ARCHITEW6432") or platform.machine()).lower()
    return {"amd64":"x86_64","x86_64":"x86_64","arm64":"aarch64","aarch64":"aarch64","x86":"i686","i386":"i686","i686":"i686"}.get(v)

def foreign(path):
    return bool(re.search(r"(?i)(?:^|[\\\\/ ])(?:c?labieo|riko)(?=[_\\\\/ .-]|brain|industry|$)",str(path or "")))

def install_root(state,checkout):
    stage,_=control.private_staging_root(state,checkout)
    return private_path(stage.parent/"runtime")

def destination(root,arch):return private_path(root/("flux-python-"+VERSION+"-"+RELEASE+"-"+arch))
def archive_name(arch):return "cpython-"+VERSION+"+"+RELEASE+"-"+arch+"-pc-windows-msvc-install_only_stripped.tar.gz"
def sha(path,limit):
    p=private_path(path)
    if not p.is_file() or p.stat().st_size>limit:raise ValueError("invalid runtime file")
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def valid_core(root,arch):
    try:
        root=private_path(root)
        receipt=private_path(root/"flux-runtime-receipt.json")
        if not receipt.is_file() or receipt.stat().st_size>4096:return False
        r=json.loads(receipt.read_text(encoding="utf8"))
        if r.get("version")!=VERSION or r.get("release")!=RELEASE or r.get("archive_sha256")!=ASSETS[arch] or set(r.get("core",{}))!=set(CORE):return False
        return all(sha(root/"python"/n,MAX_ARCHIVE)==r["core"][n] for n in CORE)
    except (OSError,ValueError,TypeError,KeyError):return False

def clean_environment(probe=False,source=None):
    original=os.environ if source is None else source
    standard={"SYSTEMROOT","SYSTEMDRIVE","WINDIR","COMSPEC","HOME","USERPROFILE","LOCALAPPDATA","APPDATA","TEMP","TMP","PATHEXT","PATH","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMW6432"}
    result={}
    for k,v in original.items():
        name=k.upper()
        if name.startswith(("PYTHON","VIRTUAL_ENV","CONDA","TCL_","TK_","LABIEO","CLABIEO","RIKO","NODE_OPTIONS","NODE_PATH")):continue
        if probe and name not in standard:continue
        if name=="PATH":v=os.pathsep.join(p for p in v.split(os.pathsep) if not foreign(p))
        result[k]=v
    return result

def probe(exe,tk_window=False):
    """No project credentials, no startup/site hooks, verify Tcl/Tk and stdlib."""
    code=("import sys,sqlite3,ctypes,ssl,tkinter,hashlib,json; "
          "assert sys.version_info[:3]==(3,12,16); "
          "t=tkinter.Tcl(); assert t.eval('info patchlevel'); "
          "assert sqlite3.connect(':memory:').execute('select 1').fetchone()==(1,); "
          +("w=tkinter.Tk(); w.withdraw(); w.update_idletasks(); w.destroy(); " if tk_window else "")+
          "print(json.dumps({'exe':sys.executable,'base':sys.base_prefix,'tk':tkinter.TkVersion}))")
    p=subprocess.run([str(exe),"-I","-S","-B","-c",code],env=clean_environment(True),stdin=subprocess.DEVNULL,
          capture_output=True,text=True,timeout=30,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    data=json.loads(p.stdout)
    if Path(data["exe"]).resolve()!=Path(exe).resolve() or Path(data["base"]).resolve()!=Path(exe).parent.resolve() or foreign(data["base"]) or not isinstance(data["tk"],(int,float)):raise ValueError("runtime not independent")
    return True

def download(archive,arch):
    class FixedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            u=urlparse(newurl)
            if u.scheme!="https" or u.hostname not in {"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"} or u.username or u.password or u.port:
                raise ValueError("unsafe runtime redirect")
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    opener=urllib.request.build_opener(FixedRedirect())
    url="https://github.com/astral-sh/python-build-standalone/releases/download/"+RELEASE+"/"+archive_name(arch)
    start=time.monotonic();count=0
    with opener.open(urllib.request.Request(url,headers={"User-Agent":"LEVIF-FLUX-TITAN-runtime"}),timeout=15) as response,Path(archive).open("xb") as f:
        while True:
            if time.monotonic()-start>180:raise TimeoutError("runtime download deadline")
            b=response.read(1024*1024)
            if not b:break
            count+=len(b)
            if count>MAX_ARCHIVE:raise ValueError("runtime download exceeds bound")
            f.write(b)
        f.flush();os.fsync(f.fileno())

def extract_verified(archive,root,arch,verify_probe=probe):
    if sha(archive,MAX_ARCHIVE)!=ASSETS[arch]:raise ValueError("runtime archive checksum mismatch")
    root=private_path(root);root.mkdir(parents=True,exist_ok=True)
    dest=destination(root,arch)
    if dest.exists():
        if valid_core(dest,arch):return dest
        raise ValueError("existing runtime conflict")
    tmp=Path(tempfile.mkdtemp(prefix=".flux-python-",dir=root))
    try:
        seen=set();total=members=0
        with tarfile.open(archive,mode="r:gz") as tar:
            for member in tar:
                members+=1
                name=member.name
                if members>MAX_MEMBERS or "\\" in name or ":" in name or name.startswith("/") or not name:raise ValueError("unsafe runtime member")
                # Archive root is always python/; accept ./ prefix only for tar compatibility.
                if name.startswith("./"):name=name[2:]
                p=PurePosixPath(name)
                if not p.parts or p.parts[0]!="python" or any(x in (".","..") or x.endswith((" ",".")) or any(ord(c)<32 or c in '<>:"|?*' for c in x) or re.fullmatch(r"(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?",x) for x in p.parts):
                    raise ValueError("unsafe runtime path")
                canonical="/".join(p.parts).casefold()
                if canonical in seen:raise ValueError("duplicate runtime member")
                seen.add(canonical)
                target=tmp.joinpath(*p.parts)
                if member.isdir():target.mkdir(parents=True,exist_ok=True);continue
                if not member.isfile() or member.size<0:raise ValueError("unsupported runtime member")
                total+=member.size
                if total>MAX_EXPANDED:raise ValueError("expanded runtime too large")
                target.parent.mkdir(parents=True,exist_ok=True)
                inp=tar.extractfile(member)
                if inp is None:raise ValueError("invalid runtime member")
                with inp,target.open("xb") as f:
                    remaining=member.size
                    while remaining:
                        b=inp.read(min(1024*1024,remaining))
                        if not b:raise ValueError("truncated runtime member")
                        f.write(b);remaining-=len(b)
        # Exact pinned archive already verified. Record hashes for later core checks.
        core={n:sha(tmp/"python"/n,MAX_ARCHIVE) for n in CORE}
        verify_probe(tmp/"python"/"python.exe")
        receipt={"version":VERSION,"release":RELEASE,"architecture":arch,"archive_sha256":ASSETS[arch],"core":core}
        (tmp/"flux-runtime-receipt.json").write_text(json.dumps(receipt),encoding="utf8")
        if dest.exists():raise ValueError("runtime destination appeared")
        os.rename(tmp,dest)
        # Relocated self-contained Python must still pass.
        verify_probe(dest/"python"/"python.exe")
        return dest
    finally:
        if tmp.exists():shutil.rmtree(tmp)  # only this installer-created temporary directory

def status(state,value,**extra):
    control.atomic_json(Path(state)/"python-runtime-status.json",{"status":value,"updated_at":time.time(),**extra})

def _ensure_locked(state,checkout,allow_download=True):
    arch=architecture()
    if arch not in ASSETS:status(state,"unsupported_architecture");return None
    root=install_root(state,checkout);dest=destination(root,arch)
    if dest.exists():
        if not valid_core(dest,arch):status(state,"runtime_existing_conflict");return None
        try:probe(dest/"python"/"python.exe")
        except (OSError,ValueError,subprocess.SubprocessError):status(state,"runtime_probe_failed");return None
        status(state,"runtime_verified");return dest/"python"/"python.exe"
    if not allow_download:return None
    root.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(root).free<1024**3:status(state,"runtime_low_disk");return None
    status(state,"runtime_downloading")
    try:
        with tempfile.TemporaryDirectory(prefix=".flux-python-download-",dir=root) as d:
            archive=Path(d)/"python.tar.gz";download(archive,arch)
            result=extract_verified(archive,root,arch)
        status(state,"runtime_verified");return result/"python"/"python.exe"
    except (OSError,ValueError,KeyError,tarfile.TarError,subprocess.SubprocessError):
        status(state,"runtime_deferred");return None

def ensure(state,checkout,allow_download=True):
    """Serialize only runtime provisioning, never hold the production cycle lock."""
    if os.name!="nt":return None
    import msvcrt
    root=install_root(state,checkout);root.mkdir(parents=True,exist_ok=True)
    lock=private_path(root/"flux-python-provision.lock")
    with lock.open("a+b") as f:
        if f.tell()==0:f.write(b"0");f.flush()
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return None
        try:return _ensure_locked(state,checkout,allow_download)
        finally:
            f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

# Skip idle waiting only after verified, fresh useful work. Error, pause, resource
# gates and no-work cycles retain the existing bounded backoff.
CYCLE_START = "$fluxCycleStarted = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0"
CYCLE_DELAY = r'''$fluxCycleExit = $LASTEXITCODE
$fluxContinue = $false
if ($fluxCycleExit -eq 0) {
    try {
        $fluxCycle = Get-Content -LiteralPath (Join-Path $env:FLUX_TITAN_DATA 'integrated-cycle.json') -Raw -ErrorAction Stop | ConvertFrom-Json
        $fluxFlow = Get-Content -LiteralPath (Join-Path $env:FLUX_TITAN_DATA 'throughput-status.json') -Raw -ErrorAction Stop | ConvertFrom-Json
        $fluxPlan = Get-Content -LiteralPath (Join-Path $env:FLUX_TITAN_DATA 'titan-plan.json') -Raw -ErrorAction Stop | ConvertFrom-Json
        $fluxFresh = $fluxCycle.started_at -ge $fluxCycleStarted -and $fluxCycle.phase -eq 'cycle_finished' -and $fluxFlow.updated_at -ge $fluxCycle.started_at -and $fluxPlan.generated_at -ge $fluxCycle.started_at
        $fluxDesign = $fluxPlan.local_design
        $fluxProgress = $fluxFlow.delta.manufactured_products -gt 0 -or ($null -eq $fluxDesign.status -and ($fluxDesign.proposal_requests -gt 0 -or $fluxDesign.review_requests -gt 0))
        $fluxContinue = $fluxFresh -and $fluxProgress -and -not @($fluxFlow.reasons | Where-Object { $_ -match '^resource_(critical_memory_pressure|low_available_memory|low_disk|operator_pause|evaluation_backpressure)$' })
    } catch { $fluxContinue = $false }
}
if (-not $fluxContinue) { Start-Sleep -Seconds 300 }'''


def continuous_runner(text, launch):
    # Only the existing single FLUX loop and its single unconditional wait.
    # Preserve all unknown/custom scripts unchanged.
    if CYCLE_START in text or "$fluxContinue" in text:
        return text
    lines = text.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.strip() == launch]
    waits = [i for i, line in enumerate(lines) if line.strip() == "Start-Sleep -Seconds 300"]
    loops = [i for i,line in enumerate(lines) if line.strip() == "while ($true) {"]
    if len(matches) != 1 or len(waits) != 1 or len(loops) != 1:
        return text
    i,j = matches[0],waits[0]
    if not loops[0] < i < j or j+1 >= len(lines) or lines[j+1].strip() != "}":
        return text
    # The legacy main runner records exit status before its wait; the
    # isolated runner goes directly from child exit to the wait.
    middle = [line.strip() for line in lines[i+1:j]]
    if middle and middle != [
        "$status = @{ utc = [DateTime]::UtcNow.ToString('o'); exit_code = $LASTEXITCODE }",
        r'$status | ConvertTo-Json | Set-Content -Encoding UTF8 "$env:FLUX_TITAN_DATA\runner-status.json"']:
        return text
    indent = lines[i][:len(lines[i])-len(lines[i].lstrip())]
    waitindent = lines[j][:len(lines[j])-len(lines[j].lstrip())]
    if indent != waitindent:
        return text
    newline = "\r\n" if lines[i].endswith("\r\n") else "\n"
    lines[j] = newline.join(waitindent+part for part in CYCLE_DELAY.splitlines()) + newline
    lines.insert(i,indent+CYCLE_START+newline)
    return "".join(lines)


def repair_runner_scripts(state,exe):
    """Update only exact installed FLUX launch lines, with backup and no task stop."""
    state=Path(state).resolve()
    exe=Path(exe).resolve()
    if foreign(exe) or not exe.is_file() or exe.name.lower()!="python.exe" or "flux-python-" not in str(exe).lower():return {"updated":0,"deferred":True}
    updated=0;deferred=False
    def quote(p):return "'"+str(p).replace("'","''")+"'"
    expected={
      "run-factory.ps1":("py -3.12 flux/factory/factory.py --progressive","& "+quote(exe)+" -E -s -S -B flux/factory/factory.py --progressive"),
      "run-factory-isolated.ps1":("py -3.12 'D:\\FLUX-TITAN-RUNTIME\\flux\\factory\\isolated_cycle.py' --data $env:FLUX_TITAN_DATA","& "+quote(exe)+" -E -s -S -B 'D:\\FLUX-TITAN-RUNTIME\\flux\\factory\\isolated_cycle.py' --data $env:FLUX_TITAN_DATA")}
    for name,(old,new) in expected.items():
        p=state/name
        if not p.exists():continue
        try:
            if p.is_symlink() or p.resolve()!=p or p.stat().st_size>65536:raise ValueError("unsafe runner file")
            raw=p.read_bytes()
            text=raw.decode("utf-8-sig")
            if "$env:FLUX_TITAN_DATA = "+quote(state) not in text or "runner.lock" not in text:raise ValueError("not exact FLUX runner")
            if new in text and old not in text:
                candidate=text
            else:
                if len(re.findall(r"(?m)^\s*"+re.escape(old)+r"\s*$",text))!=1:raise ValueError("unknown FLUX launch line")
                candidate=text.replace(old,new,1)
            candidate=continuous_runner(candidate,new)
            if candidate==text:continue
            changed=candidate.encode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8")
            backup=state/(name+".flux-backup-"+hashlib.sha256(raw).hexdigest()[:16])
            if backup.exists():
                if backup.is_symlink() or backup.read_bytes()!=raw:raise ValueError("runner backup conflict")
            else:
                with backup.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
            fd,temp=tempfile.mkstemp(prefix=".flux-runner-",dir=state)
            try:
                with os.fdopen(fd,"wb") as f:f.write(changed);f.flush();os.fsync(f.fileno())
                if p.read_bytes()!=raw:raise ValueError("runner changed concurrently")
                os.replace(temp,p);updated+=1
            finally:Path(temp).unlink(missing_ok=True)
        except (OSError,ValueError,UnicodeError):deferred=True
    return {"updated":updated,"deferred":deferred}

def choose(state,checkout):
    """Only Windows; real shared-project runtime is never used for new factory work."""
    if os.name!="nt":return None
    current=Path(sys.executable).resolve()
    if not foreign(current):
        return None
    runtime=ensure(state,checkout,allow_download=True)
    if runtime is None:raise RuntimeError("Independent FLUX Python unavailable")
    return runtime

def handoff(state,checkout,script,args,windows=None):
    """Before acquiring production lock. Parent runs only a bounded bootstrap."""
    if not (os.name=="nt" if windows is None else windows):return None
    current=Path(sys.executable).resolve()
    if not foreign(current):
        # The independent runtime repairs persistent launch lines at its first start.
        if "flux-python-" in str(current).lower():
            outcome=repair_runner_scripts(state,current)
            status(state,"runtime_private_active",**outcome)
        return None
    try:exe=choose(state,checkout)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):return 75
    if exe is None or exe==current or foreign(exe):return 75
    env=clean_environment()
    env["FLUX_TITAN_DATA"]=str(Path(state).resolve())
    try:return subprocess.call([str(exe),"-E","-s","-S","-B",str(Path(script).resolve()),*args],
        cwd=str(Path(script).resolve().parent),env=env)
    except OSError:return 75

def cadence_candidate(state,exe):
    """Prove the installed main runner is exactly a V57 repair of a backed-up loop.
    No unrecognized or isolated runner is ever eligible for a reload.
    """
    state=Path(state).resolve();path=state/"run-factory.ps1"
    if not path.is_file() or path.is_symlink() or path.resolve()!=path or path.stat().st_size>65536:return None
    raw=path.read_bytes();text=raw.decode("utf-8-sig")
    launch="& '"+str(Path(exe).resolve()).replace("'","''")+"' -E -s -S -B flux/factory/factory.py --progressive"
    owner="$env:FLUX_TITAN_DATA = '"+str(state).replace("'","''")+"'"
    if owner not in text or "runner.lock" not in text or CYCLE_START not in text:return None
    backups=list(state.glob("run-factory.ps1.flux-backup-*"))
    if len(backups)>100:return None
    for backup in backups:
        if backup.is_symlink() or not backup.is_file() or backup.resolve()!=backup or backup.stat().st_size>65536:continue
        old=backup.read_bytes()
        if backup.name!="run-factory.ps1.flux-backup-"+hashlib.sha256(old).hexdigest()[:16]:continue
        before=old.decode("utf-8-sig")
        # Only the previous independent main loop with its actual post-exit
        # status record and unconditional delay is a safe idle predecessor.
        if "runner-status.json" not in before or CYCLE_START in before or owner not in before:continue
        repaired=continuous_runner(before,launch)
        if repaired!=before and repaired==text:return (str(path),hashlib.sha256(raw).hexdigest())
    return None

# The old PowerShell loop may still have the former launcher loaded in memory.
# Only its already-idle, exact FLUX scheduled task may be restarted.
def memory_recycle_evidence(state,cycle,now=None):
    """Only a fresh, successful idle cycle suffering repeated memory deferral.

    A single controlled runner recycle per unchanged product count is allowed.
    This reclaims only our own runner/console allocations; it cannot free RAM
    owned by other applications. No arbitrary process is ever terminated.
    """
    now=time.time() if now is None else now
    try:
        if cycle.get("phase")!="cycle_finished" or cycle.get("paused") or cycle.get("invalid_control") or cycle.get("current_stage") is not None:return None
        started=float(cycle["started_at"])
        def report(name):
            with (Path(state)/name).open("rb") as f:raw=f.read(4*1024**2+1)
            if len(raw)>4*1024**2:raise ValueError("report too large")
            return json.loads(raw.decode("utf-8-sig"))
        plan=report("titan-plan.json");flow=report("throughput-status.json")
        if not started<=float(plan["generated_at"])<=now or not started<=float(flow["updated_at"])<=now:return None
        if plan["local_design"]["status"]!="resource_deferred":return None
        decision=plan["resource_decisions"]["ollama"]
        if "windows_ollama_memory_reserve" not in decision["reasons"]:return None
        if any(reason in decision["reasons"] for reason in ("windows_cpu_high","windows_cpu_saturated","operator_pause","low_disk","evaluation_backpressure","evaluation_disabled")):return None
        free=decision["resources"]["available_memory_bytes"];reserve=decision.get("ollama_reserve_bytes",6*control.GIB)
        count=flow["counters"]["manufactured_distinct_total"];stalled=flow["cycles_without_growth"]
        if any(type(x) is not int for x in (free,reserve,count,stalled)):return None
        if not (3*control.GIB<=free<reserve<=6*control.GIB and count>=0 and stalled>=3):return None
        if flow.get("delta",{}).get("manufactured_distinct_total")!=0:return None
        settings=control.load(state)
        if not control.ollama_enabled(settings,state) or not control.enabled(settings,"innovation_evaluation"):return None
        return {"count":count,"reserve":reserve}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return None


def schedule_idle_cutover(state,checkout,result,windows=None,memory_recycle=False):
    if not (os.name=="nt" if windows is None else windows) or result!=0:return "not_required"
    state=Path(state).resolve();exe=Path(sys.executable).resolve()
    if foreign(exe) or "flux-python-" not in str(exe).lower():return "not_required"
    p=state/"python-launcher-cutover.json"
    try:
        cycle=json.loads((state/"integrated-cycle.json").read_text(encoding="utf-8-sig"))
        if cycle.get("pid")!=os.getpid() or cycle.get("phase") not in ("cycle_finished","paused") or cycle.get("current_stage") is not None or not 0<=time.time()-float(cycle["updated_at"])<=90:return "not_idle"
        proof=json.loads((state/"runtime-isolation-status.json").read_text(encoding="utf-8-sig"))
        parent=proof.get("parent_runner")
        if proof.get("runner")!="flux" or not 0<=time.time()-float(proof.get("t",0))<=1800:return "awaiting_parent_proof"
        if parent=="headless_flux_task":return "not_required"
        if parent not in ("shared_flux_task","independent_flux_task"):return "awaiting_parent_proof"
        cadence=parent=="independent_flux_task"
        fingerprint=None
        evidence=None
        headless=None
        if memory_recycle:
            if not cadence:return "not_required"
            evidence=memory_recycle_evidence(state,cycle)
            if evidence is None:return "not_required"
        if cadence:
            if cycle.get("phase")!="cycle_finished" or cycle.get("invalid_control") or cycle.get("paused"):return "not_idle"
            candidate=cadence_candidate(state,exe)
            if candidate is None:return "not_required"
            p=state/("python-memory-recycle.json" if memory_recycle else "python-cadence-cutover.json")
            fingerprint=candidate[1]
        # Headless is considered only after the actual console cleanup failed and
        # repeated memory deferral remains confirmed. Staging is private and inert.
        if memory_recycle and HEADLESS_MIGRATION_READY:
            try:
                receipt=json.loads((state/"console-scrollback-status.json").read_text(encoding="utf-8-sig"))
                if receipt.get("status")=="no_gain":
                    import headless_runtime
                    headless=headless_runtime.expected(state,exe,prepare=True)
                    if headless:
                        helper=Path(__file__).resolve().with_name("headless_migration.ps1")
                        helper_hash=headless_runtime._hash(helper)
                        rollback_hash=headless_runtime._hash(helper.with_name("headless_rollback.ps1"))
                        p=state/"headless-cutover.json"
            except (OSError,ValueError,TypeError,KeyError,AttributeError):headless=None
        prior=json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}
        if memory_recycle:
            # Even a failed/suspended watchdog must not lead to restart loops.
            if prior.get("manufactured_count")==evidence["count"] and prior.get("status") in ("armed","restart_requested","restart_complete","headless_restart_requested","headless_action_verified","headless_start_observed","headless_start_unconfirmed","headless_rolled_back","headless_deferred"):
                return "memory_recycle_already_attempted"
            if type(prior.get("updated_at")) in (int,float) and time.time()-prior["updated_at"]<6*3600:return "cooldown"
        else:
            if cadence and prior.get("fingerprint")!=fingerprint:prior={}
            if prior.get("status") in ("restart_requested","restart_complete","cadence_current"):return prior["status"]
            if type(prior.get("updated_at")) in (int,float) and time.time()-prior["updated_at"]<300:return "cooldown"
        # Launch only if the two known scripts are exact FLUX data owners and
        # at least one contains the verified private Python command.
        candidates=[]
        for name in ("run-factory.ps1","run-factory-isolated.ps1"):
            path=state/name
            if not path.is_file() or path.is_symlink() or path.stat().st_size>65536:continue
            raw=path.read_text(encoding="utf-8-sig")
            if ("$env:FLUX_TITAN_DATA = '"+str(state).replace("'","''")+"'") in raw and "runner.lock" in raw and ("& '"+str(exe).replace("'","''")+"' -E -s -S -B") in raw:candidates.append(str(path))
        if cadence:candidates=[candidate[0]] if candidate[0] in candidates else []
        if not candidates:return "runner_not_verified"
        cfg={"state":str(state),"worker":os.getpid(),"scripts":candidates,"exe":str(exe),"cycle_at":float(cycle["updated_at"]),"guard_file":str(Path(__file__).resolve().with_name("watchdog_guard.ps1")),"allow_watch_enable":not cadence and cycle.get("phase")=="cycle_finished" and not cycle.get("invalid_control") and not cycle.get("paused"),"cadence":cadence,"fingerprint":fingerprint,"report_name":p.name,
             "memory":memory_recycle,"manufactured_count":evidence["count"] if evidence else None,
             "memory_reserve":evidence["reserve"] if evidence else None}
        if headless:cfg.update(headless=True,headless_sha=headless["receipt_sha"],headless_helper_hash=helper_hash,headless_rollback_hash=rollback_hash)
        import base64
        encoded=base64.b64encode(json.dumps(cfg).encode()).decode()
        script=r'''
$ErrorActionPreference='Stop'
$c=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__CONFIG__')) | ConvertFrom-Json
$report=Join-Path $c.state $c.report_name
function Save([string]$s) {
 $tmp=$report+'.tmp'
 @{status=$s;fingerprint=$c.fingerprint;manufactured_count=$c.manufactured_count;updated_at=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()}|ConvertTo-Json -Compress|Set-Content -LiteralPath $tmp -Encoding UTF8
 Move-Item -LiteralPath $tmp -Destination $report -Force
}
function Get-FluxRunnerHash([string]$runner) {
 # Native .NET avoids reliance on ambient PowerShell modules, which FLUX isolates.
 $stream=[IO.File]::Open($runner,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
 try {
  if ($stream.Length -gt 65536) {throw 'Runner too large'}
  $sha=[Security.Cryptography.SHA256]::Create()
  try {return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','').ToLowerInvariant()} finally {$sha.Dispose()}
 } finally {$stream.Dispose()}
}
function Test-CadenceParent($created,[string]$runner) {
 # Must prove the process started before the precise on-disk replacement.
 if (!($created -is [DateTime])) {return $false}
 if ($c.memory) {return ([DateTime]::UtcNow-$created.ToUniversalTime()).TotalHours -ge 2}
 return $created.ToUniversalTime() -lt (Get-Item -LiteralPath $runner -ErrorAction Stop).LastWriteTimeUtc
}
function Inspect-Task {
 $script:guard='deferred_task_lookup'
 try {$task=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -TaskPath '\' -ErrorAction Stop}catch{return $null}
 $script:guard='deferred_task_state'
 if (@($task).Count -ne 1 -or $task.State -ne 'Running' -or [string]$task.Settings.MultipleInstances -ne 'IgnoreNew') {return $null}
 $script:guard='deferred_task_owner'
 $me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
 try{$u=[string]$task.Principal.UserId; $sid=if($u -match '^S-1-'){$u}else{([System.Security.Principal.NTAccount]::new($u)).Translate([System.Security.Principal.SecurityIdentifier]).Value};if($sid -ne $me){return $null}}catch{return $null}
 $script:guard='deferred_task_action'
 if (@($task.Actions).Count -ne 1) {return $null}
 $a=$task.Actions[0]
 if ([IO.Path]::GetFileName($a.Execute) -ine 'powershell.exe') {return $null}
 $runnerFile=$null
 foreach ($s in $c.scripts) {
  $expected='-NoProfile -ExecutionPolicy Bypass -File "'+$s+'"'
  # Windows paths and these fixed PowerShell switches are case-insensitive.
  # Only the exact installer action is accepted; no extra switches or command.
  if (([string]$a.Arguments).Trim() -ieq $expected) {$runnerFile=$s;break}
 }
 if (!$runnerFile -or !(Test-Path -LiteralPath $runnerFile -PathType Leaf)) {return $null}
 $script:guard='deferred_task_script'
 $body=Get-Content -LiteralPath $runnerFile -Raw
 if (!$body.Contains("& '"+$c.exe.Replace("'","''")+"' -E -s -S -B")) {return $null}
 if ($c.cadence) {
  $script:guard='deferred_cadence_hash'
  if ((Get-FluxRunnerHash $runnerFile) -ine $c.fingerprint) {return $null}
 }
 $script:guard='deferred_watchdog_lookup'
 try {$watch=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop}catch{return $null}
 $script:guard='deferred_watchdog_multiple'
 if (@($watch).Count -ne 1 -or @($watch.Actions).Count -ne 1 -or [string]$watch.Settings.MultipleInstances -ne 'IgnoreNew') {return $null}
 $script:guard='deferred_watchdog_owner'
 try{$u=[string]$watch.Principal.UserId; $sid=if($u -match '^S-1-'){$u}else{([System.Security.Principal.NTAccount]::new($u)).Translate([System.Security.Principal.SecurityIdentifier]).Value};if($sid -ne $me){return $null}}catch{return $null}
 $script:guard='deferred_watchdog_exec'
 if ([IO.Path]::GetFileName($watch.Actions[0].Execute) -ine 'powershell.exe') {return $null}
 $script:guard='deferred_watchdog_command'
 if (!(Test-Path -LiteralPath $c.guard_file -PathType Leaf)) {return $null}
 try { . $c.guard_file } catch {$script:guard='deferred_watchdog_helper';return $null}
 try {if (!(Ensure-FluxWatchdogCommand $watch $c.state $c.allow_watch_enable)) {return $null}} catch {$script:guard='deferred_watchdog_helper';return $null}
 try {$watch=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop}catch{$script:guard='deferred_watchdog_readback';return $null}
 $arguments=([string]$watch.Actions[0].Arguments).Trim()
 $script:guard='deferred_watchdog_trigger'
 $validTrigger=$false
 foreach($trigger in @($watch.Triggers)){
  if ($trigger.Enabled -eq $false -or !$trigger.Repetition) {continue}
  try{
   $interval=$trigger.Repetition.Interval
   $duration=if($interval -is [TimeSpan]){$interval}else{[Xml.XmlConvert]::ToTimeSpan([string]$interval)}
   if($duration.TotalSeconds -ge 60 -and $duration.TotalSeconds -le 300){$validTrigger=$true}
  }catch{}
 }
 if (!$validTrigger) {return $null}
 if ($watch.State -eq 'Disabled') {
  $script:guard='deferred_watchdog_disabled'
  if (!$c.allow_watch_enable) {return $null}
  # Only the existing, exact and owner-matched recovery task can be enabled.
  # Preserve its XML first; no action/task/trigger is replaced or created.
  try{
   $backup=Join-Path $c.state ('flux-watchdog-backup-'+[Guid]::NewGuid().ToString('N')+'.xml')
   $xml=Export-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop
   if (![string]::IsNullOrWhiteSpace($xml)){[IO.File]::WriteAllText($backup,$xml)}else{return $null}
   Enable-ScheduledTask -InputObject $watch -ErrorAction Stop|Out-Null
   $again=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop
   if ($again.State -eq 'Disabled' -or @($again.Actions).Count -ne 1 -or ([string]$again.Actions[0].Arguments).Trim() -cne $arguments) {return $null}
  }catch{return $null}
 }
 $script:guard='deferred_watchdog_schedule'
 try{
  $next=(Get-ScheduledTaskInfo -TaskName 'LEVIF FLUX TITAN Watchdog' -TaskPath '\' -ErrorAction Stop).NextRunTime
  $seconds=($next-(Get-Date)).TotalSeconds
  if ($seconds -lt -5 -or $seconds -gt 360){return $null}
 }catch{return $null}
 $script:guard='deferred_task_identity'
 return $runnerFile
}
try {
 $runner=Inspect-Task
 if (!$runner) {Save $script:guard;exit 0}
 $waiters=@();$pidNow=[int]$c.worker;$parentFound=$false;$foreignFound=$false;$runnerPid=0;$runnerCreated=$null
 for ($i=0;$i -lt 12 -and $pidNow -gt 0;$i++) {
  $q=Get-CimInstance Win32_Process -Filter "ProcessId=$pidNow" -OperationTimeoutSec 5 -ErrorAction Stop
  if (!$q) {break}
  if ($q.Name -match '^(python[w]?|py[w]?)\.exe$') {
   $waiters+=@{id=[int]$q.ProcessId;created=$q.CreationDate}
   if ($q.ExecutablePath -match '(?i)[\\/](c?labieo|riko)(?=[_\\/ .-]|brain|industry|$)') {$foreignFound=$true}
  }
  if ($q.Name -ieq 'powershell.exe' -and ([string]$q.CommandLine).IndexOf($runner,[StringComparison]::OrdinalIgnoreCase) -ge 0) {
   $parentFound=$true;$runnerPid=$q.ProcessId;$runnerCreated=$q.CreationDate;break
  }
  $pidNow=[int]$q.ParentProcessId
 }
 if ($c.cadence) {
  if (!$parentFound -or $foreignFound -or $waiters.Count -lt 1) {Save 'not_independent_scheduled_parent';exit 0}
  if (!($runnerCreated -is [DateTime])) {Save 'deferred_task_identity';exit 0}
  if (!(Test-CadenceParent $runnerCreated $runner)) {if ($c.memory) {Save 'memory_runner_recent'} else {Save 'cadence_current'};exit 0}
 } elseif (!$parentFound -or !$foreignFound -or $waiters.Count -lt 2) {Save 'not_shared_scheduled_parent';exit 0}
 Save 'armed'
 $deadline=[DateTime]::UtcNow.AddSeconds(90)
 do {
  $active=$false
  foreach ($w in $waiters) {
   $qid=$w.id
   $q=Get-CimInstance Win32_Process -Filter "ProcessId=$qid" -OperationTimeoutSec 5 -ErrorAction Stop
   if ($q -and $q.CreationDate -eq $w.created) {$active=$true}
  }
  if (!$active) {break}
  Start-Sleep -Seconds 2
 } while ([DateTime]::UtcNow -lt $deadline)
 if ($active) {Save 'deferred_active_worker';exit 0}
 Start-Sleep -Seconds 2
 $status=Get-Content -LiteralPath (Join-Path $c.state 'runner-status.json') -Raw | ConvertFrom-Json
 if ($status.exit_code -ne 0 -or ([DateTimeOffset]::Parse($status.utc).ToUnixTimeSeconds()) -lt [int64]$c.cycle_at) {Save 'deferred_unverified_idle';exit 0}
 if ($c.cadence) {
  $finished=Get-Content -LiteralPath (Join-Path $c.state 'integrated-cycle.json') -Raw | ConvertFrom-Json
  $age=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()-[double]$finished.updated_at
  if ($finished.pid -ne $c.worker -or $finished.phase -ne 'cycle_finished' -or $finished.current_stage -or $finished.paused -or $finished.invalid_control -or $age -lt 0 -or $age -gt 90) {Save 'deferred_unverified_idle';exit 0}
  $controlFile=Join-Path $c.state 'factory-control.json'
  if (Test-Path -LiteralPath $controlFile -PathType Leaf) {
   $latestControl=Get-Content -LiteralPath $controlFile -Raw | ConvertFrom-Json
   if ($latestControl.paused -ne $false) {Save 'deferred_unverified_idle';exit 0}
  }
 }
 if ((Inspect-Task) -ine $runner) {Save $script:guard;exit 0}
 $q=Get-CimInstance Win32_Process -Filter "ProcessId=$runnerPid" -OperationTimeoutSec 5 -ErrorAction Stop
 if (!$q -or $q.CreationDate -ne $runnerCreated -or ([string]$q.CommandLine).IndexOf($runner,[StringComparison]::OrdinalIgnoreCase) -lt 0) {Save 'deferred_task_identity';exit 0}
 if ($c.cadence -and !(Test-CadenceParent $q.CreationDate $runner)) {if ($c.memory) {Save 'memory_runner_recent'} else {Save 'cadence_current'};exit 0}
 $workers=Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe' OR Name='py.exe' OR Name='pyw.exe'" -OperationTimeoutSec 5 -ErrorAction Stop
 if (@($workers|Where-Object {$_.CommandLine -match '(?i)[\\/]flux[\\/]factory[\\/](factory|isolated_cycle)\.py(?:["\s]|$)'}).Count -gt 0) {Save 'deferred_active_worker';exit 0}
 if ($c.memory) {
  # The worker may have released enough memory already. Check without loading
  # models, paging, deleting files, or stopping any other process.
  try {
   $osInfo=Get-CimInstance Win32_OperatingSystem -Property FreePhysicalMemory -OperationTimeoutSec 5 -ErrorAction Stop
   if (!$osInfo -or $null -eq $osInfo.FreePhysicalMemory) {Save 'memory_measurement_unavailable';exit 0}
   if ([int64]$osInfo.FreePhysicalMemory*1024 -ge [int64]$c.memory_reserve) {Save 'memory_already_recovered';exit 0}
  } catch {Save 'memory_measurement_unavailable';exit 0}
 }
__HEADLESS__
 # This is the verified idle PowerShell FLUX task, not a worker or another project.
 Save 'restart_requested'
 try {Stop-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -TaskPath '\' -ErrorAction Stop} catch {Save 'deferred_stop_refused';exit 0}
 # Watchdog is verified above and starts the same task if this helper is killed with it.
 for ($i=0;$i -lt 20;$i++) {
  $s=(Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -TaskPath '\').State
  if ($s -eq 'Ready') {Start-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -TaskPath '\';Save 'restart_complete';break}
  if ($s -eq 'Running' -and $i -gt 2) {Save 'restart_complete';break}
  Start-Sleep -Seconds 1
 }
} catch {if (!(Test-Path -LiteralPath $report) -or ((Get-Content -LiteralPath $report -Raw|ConvertFrom-Json).status -ne 'restart_requested')) {Save 'deferred'}}
'''.replace("__CONFIG__",encoded)
        script=script.replace("__HEADLESS__",r''' if ($c.headless) {
  $hp=[IO.Path]::Combine([IO.Path]::GetDirectoryName($c.guard_file),'headless_migration.ps1')
  if ((Get-FluxRunnerHash $hp) -ine $c.headless_helper_hash) {Save 'headless_deferred';exit 0}
  . $hp
  Invoke-FluxHeadlessMigration $c $runner $runnerPid $runnerCreated
  exit 0
 }
''' if headless else "")
        system=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        if not system.is_file():return "deferred"
        env=clean_environment(True)
        # Keep the encoded command below Windows' command-line limit without
        # removing executable statements or changing the parsed control flow.
        script="\n".join(line for line in script.splitlines() if not line.lstrip().startswith("#"))
        command=base64.b64encode(script.encode("utf-16le")).decode("ascii")
        if len(command)>(32000 if headless else 30000):return "deferred"
        args=[str(system),"-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-EncodedCommand",command]
        if len(subprocess.list2cmdline(args))>=32767:return "deferred"
        control.atomic_json(p,{"status":"checking","updated_at":time.time(),"fingerprint":fingerprint,"manufactured_count":evidence["count"] if evidence else None})
        child=subprocess.Popen(args,env=env,cwd=str(state),
             stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
             creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        # Wait briefly for the helper to identify the real parent while we are alive.
        until=time.monotonic()+15
        while child.poll() is None and time.monotonic()<until:
            try:
                status=json.loads(p.read_text(encoding="utf-8-sig")).get("status")
                if status!="checking":return status
            except (OSError,ValueError):pass
            time.sleep(.25)
        return "checking"
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):return "deferred"


