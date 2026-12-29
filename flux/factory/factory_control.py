"""Persistent local operator controls; no credentials or process termination."""
import json, os, tempfile, time
from pathlib import Path
MODULES = {
    "design_and_build":"Moteur TITAN","discovery":"Découverte des besoins",
    "innovation_evaluation":"Évaluation technique","approved_build":"Fabrication approuvée",
    "experimental":"Prototypes privés","production":"Générateurs historiques",
    "utilities":"Utilitaires Python","python":"Packs Python","make":"Blueprints Make locaux",
    "web":"Sites web","apps":"Applications","inventory_and_publication":"Inventaire / qualification",
    "publication":"Publication des métadonnées","storage":"Contrôle du stockage",
    "commerce_tests":"Tests commerciaux hors ligne","sales_preparation":"Préparation commerciale",
    "capacity":"Mesure de capacité"}
LIMITS={"batch":(1,50,20),"workers":(1,3,3),"prototypes":(1,10,5),"proposals":(1,5,2)}
LEGACY_LIMITS={"batch":20,"workers":3,"prototypes":5,"proposals":2}
CAPACITY_REVISION=2
def defaults():
    return {"schema":1,"paused":False,"modules":{k:True for k in MODULES},
            "ollama":"auto",**{k:v[2] for k,v in LIMITS.items()},"capacity_revision":CAPACITY_REVISION,"updated_at":0}
def validate(raw):
    if not isinstance(raw,dict) or raw.get("schema")!=1 or type(raw.get("paused")) is not bool or not isinstance(raw.get("modules"),dict):
        raise ValueError("invalid control schema")
    result=defaults()
    result["paused"]=raw["paused"]
    for key,value in raw["modules"].items():
        if key not in MODULES or type(value) is not bool:raise ValueError("invalid module")
        result["modules"][key]=value
    if raw.get("ollama","auto") not in ("auto","on","off"):raise ValueError("invalid Ollama mode")
    result["ollama"]=raw.get("ollama","auto")
    revision=raw.get("capacity_revision",0)
    if type(revision) is not int or revision not in (0,1,CAPACITY_REVISION):raise ValueError("invalid capacity revision")
    # Preserve manual settings. A V63 default stock preset is returned to normal;
    # no change to pause, modules or a manually customized preset.
    legacy_stock=revision==0 and all(raw.get(k,v)==v for k,v in LEGACY_LIMITS.items())
    previous_max=revision==1 and all(raw.get(k,high)==high for k,(_,high,_) in LIMITS.items())
    for key,(low,high,default) in LIMITS.items():
        value=raw.get(key,default)
        if type(value) is not int or not low<=value<=high:raise ValueError("invalid limit")
        result[key]=default if legacy_stock or previous_max else value
    updated=raw.get("updated_at",0)
    if type(updated) not in (int,float) or not 0<=updated<10**11:raise ValueError("invalid timestamp")
    result["updated_at"]=updated
    return result
def load(data):
    try:
        with (Path(data)/"factory-control.json").open("rb") as f:raw=f.read(65537)
        if len(raw)>65536:raise ValueError("control too large")
        return validate(json.loads(raw))
    except FileNotFoundError:return defaults()
    except (OSError,ValueError,TypeError):
        result=defaults()
        result.update(paused=True,invalid=True)
        return result
def atomic_json(path,value):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    name=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",dir=path.parent,delete=False) as f:
            name=f.name
            json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)
        os.replace(name,path)
    finally:
        if name and os.path.exists(name):os.unlink(name)
def save(data,raw):
    value=validate(raw)
    value["updated_at"]=time.time()
    atomic_json(Path(data)/"factory-control.json",value)
    return value
def enabled(c,key):
    return not c["paused"] and c["modules"][key]
def ollama_enabled(c,data):
    if not enabled(c,"design_and_build"):return False
    return c["ollama"]=="on" or (c["ollama"]=="auto" and (os.environ.get("FLUX_LOCAL_DESIGN")=="1" or (Path(data)/"enable-local-design").is_file()))


def _flux_ollama_port_open():
    """Probe only the dedicated local FLUX listener; never the shared default."""
    import socket
    try:
        with socket.create_connection(("127.0.0.1",11435),timeout=2):
            return True
    except OSError:
        return False

_OLLAMA_RECOVERY_COMMAND = r'''
$ErrorActionPreference = 'Stop'
$t = Get-ScheduledTask -TaskPath '\' -TaskName 'LEVIF FLUX OLLAMA' -ErrorAction SilentlyContinue
if ($null -eq $t) { Write-Output 'task_missing'; exit 0 }
if ($t.State -ne 'Ready') { Write-Output 'task_not_ready'; exit 0 }
$expected = '-NoProfile -ExecutionPolicy Bypass -File "' + $env:FLUX_EXPECTED_OLLAMA_RUNNER + '"'
if (@($t.Actions).Count -ne 1 -or $t.Actions[0].Execute -ne 'powershell.exe' -or
    $t.Actions[0].Arguments -ne $expected -or $t.Settings.MultipleInstances -ne 'IgnoreNew') {
    Write-Output 'task_identity_mismatch'; exit 0
}
# Recheck port inside the scheduler operation to avoid starting a second listener.
$c = New-Object System.Net.Sockets.TcpClient
try { $c.Connect('127.0.0.1',11435); Write-Output 'port_open'; exit 0 }
catch [System.Net.Sockets.SocketException] {}
finally { $c.Dispose() }
Start-ScheduledTask -InputObject $t -ErrorAction Stop
Write-Output 'start_requested'
'''
def _start_registered_flux_ollama(runner):
    import subprocess
    env=dict(os.environ,FLUX_EXPECTED_OLLAMA_RUNNER=str(runner))
    powershell=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    try:
        result=subprocess.run([str(powershell),"-NoProfile","-NonInteractive","-Command",_OLLAMA_RECOVERY_COMMAND],
                              env=env,capture_output=True,text=True,timeout=20,check=False,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except (OSError,subprocess.TimeoutExpired):
        return "scheduler_unavailable"
    status=result.stdout.strip()
    if result.returncode or status not in {"task_missing","task_not_ready","task_identity_mismatch","port_open","start_requested"}:
        return "scheduler_error"
    return status

def recover_local_ollama(data,settings,platform=None):
    """Retry the existing, isolated task after service failure without installing,
    killing or modifying any Windows task. Persist the attempt before starting."""
    if (platform if platform is not None else os.name)!="nt":
        return {"status":"not_windows"}
    if not ollama_enabled(settings,data):
        return {"status":"operator_disabled"}
    if _flux_ollama_port_open():
        return {"status":"port_open_unverified"}
    data=Path(data)
    runner=(data/"run-flux-ollama.ps1").resolve()
    if not runner.is_file():
        return {"status":"runner_missing"}
    report_path=data/"ollama-recovery.json"
    now=time.time()
    try:
        old=json.loads(report_path.read_text(encoding="utf-8"))
        last=old.get("attempted_at",0)
        if type(last) in (int,float) and 0<=now-last<300:
            return {"status":"cooldown","last_status":old.get("status"),"retry_after":last+300}
    except (OSError,ValueError,TypeError,AttributeError):
        pass
    report={"status":"attempting","attempted_at":now,"port":11435}
    atomic_json(report_path,report)
    report["status"]=_start_registered_flux_ollama(runner)
    atomic_json(report_path,report)
    return report


GIB=1024**3

def available_memory():
    """Available physical memory, not total installed RAM; no external tools."""
    try:
        if os.name=="nt":
            import ctypes
            class MemoryStatus(ctypes.Structure):
                _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[
                    (name,ctypes.c_ulonglong) for name in
                    ("total_phys","avail_phys","total_page","avail_page","total_virtual","avail_virtual","avail_extended")]
            info=MemoryStatus()
            info.length=ctypes.sizeof(info)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
                return int(info.avail_phys)
        else:
            with open("/proc/meminfo",encoding="ascii") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1])*1024
    except (OSError,ValueError,AttributeError,ImportError):
        pass
    return None

def busy_fraction(before,after):
    """GetSystemTimes kernel counter includes idle time (Microsoft Win32 API)."""
    idle,kernel,user=(b-a for a,b in zip(before,after))
    total=kernel+user
    if idle<0 or kernel<0 or user<0 or total<=0 or idle>kernel:return None
    return (total-idle)/total

def windows_cpu_busy():
    """Sample system-wide processor utilization without spawning a process."""
    if os.name!="nt":return None
    try:
        import ctypes
        from ctypes import wintypes
        fn=ctypes.windll.kernel32.GetSystemTimes
        def read():
            values=[wintypes.FILETIME() for _ in range(3)]
            if not fn(*(ctypes.byref(v) for v in values)):raise OSError("GetSystemTimes failed")
            return tuple((v.dwHighDateTime<<32)|v.dwLowDateTime for v in values)
        before=read()
        time.sleep(0.15)
        return busy_fraction(before,read())
    except (OSError,AttributeError,ImportError):
        return None

def lower_worker_priority():
    """Only change the current TITAN worker, never other applications."""
    if os.name!="nt":return False
    try:
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype=wintypes.HANDLE
        kernel.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        return bool(kernel.SetPriorityClass(kernel.GetCurrentProcess(),0x4000))
    except (OSError,AttributeError,ImportError):
        return False

def observe_ollama_request(data):
    """Sample available physical memory around an already admitted HTTP request.

    Whole-system deltas, not Ollama private allocations. This monitor never
    changes model, admission, request outcome, or resources. No polling of
    processes, no extra requests, no persistent thread.
    """
    from contextlib import contextmanager
    import threading
    @contextmanager
    def observe():
        stopped=threading.Event()
        initial=available_memory()
        minimum=initial if type(initial) is int else None
        count=0
        def poll():
            nonlocal minimum,count
            while not stopped.wait(.25):
                value=available_memory()
                if type(value) is int and value>=0:
                    minimum=value if minimum is None else min(minimum,value)
                    count+=1
        sampler=threading.Thread(target=poll,daemon=True)
        started=False
        try:
            sampler.start()
            started=True
        except RuntimeError:
            pass
        status="returned"
        start=time.monotonic()
        try:
            yield
        except BaseException:
            status="interrupted"
            raise
        finally:
            stopped.set()
            if started:sampler.join(timeout=1)
            final=available_memory()
            if type(final) is int and final>=0:
                minimum=final if minimum is None else min(minimum,final)
            try:
                atomic_json(Path(data)/"ollama-memory-observation.json",
                    {"updated_at":time.time(),"status":status,"before":initial,
                     "minimum":minimum,"after":final,"samples":count,
                     "elapsed_seconds":int(time.monotonic()-start)})
            except (OSError,ValueError,TypeError):
                pass
    return observe

def windows_pressure(resources):
    """A blocked sample never means a healthy machine. No work on sustained pressure."""
    if not resources.get("windows"):return None
    free=resources.get("available_memory_bytes")
    cpu=resources.get("cpu_busy_fraction")
    if free is None or cpu is None:return "windows_resource_measurement_unavailable"
    if free<3*GIB:return "windows_memory_reserve"
    if cpu>=0.95:return "windows_cpu_saturated"
    return None

def stage_pressure(data):
    # CI runs functional tests in an isolated disposable environment, not
    # a real user's background factory. Unit tests exercise this path explicitly.
    if os.name!="nt" or os.environ.get("GITHUB_ACTIONS")=="true":return None
    resources=resource_snapshot(data)
    reason=windows_pressure(resources)
    if reason:
        atomic_json(Path(data)/"resource-status.json",{"updated_at":time.time(),"stage":"resource_guard",**adaptive_budget(load(data),resources)})
    return reason

def resource_snapshot(data):
    import shutil
    cpus=max(1,os.cpu_count() or 1)
    try:load=os.getloadavg()[0]/cpus
    except (OSError,AttributeError):load=None
    return {"available_memory_bytes":available_memory(),"cpu_count":cpus,
            "load_per_cpu":load,"disk_free_bytes":shutil.disk_usage(data).free,
            "windows":os.name=="nt","cpu_busy_fraction":windows_cpu_busy() if os.name=="nt" else None}

# Keep the existing six-GiB default unless a specific, local model has
# a complete footprint estimate. Never infer RAM usage just from a model name.
OLLAMA_DEFAULT_RESERVE = 6 * GIB
OLLAMA_MIN_RESERVE = 4 * GIB
# Operator-authorized admission threshold for the audited cold Qwen3 4B only.
OLLAMA_OPERATOR_RESERVE = 4 * GIB

def _ollama_metadata(endpoint, payload=None):
    """Bounded, local-only metadata requests; no inference or model loading."""
    import urllib.request
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    if endpoint not in ("tags","show","ps"): raise ValueError("metadata endpoint")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request("http://127.0.0.1:11435/api/"+endpoint,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type":"application/json"})
    with opener.open(req,timeout=2) as response:
        raw=response.read(262145)
    if len(raw)>262144: raise ValueError("metadata too large")
    result=json.loads(raw)
    if not isinstance(result,dict): raise ValueError("metadata structure")
    return result

def estimate_ollama_reserve(model,tags,show,running):
    """Admission threshold for the audited cold Qwen3 4B configuration.

    The stored model size is not a measured working set. Count all weights,
    a full-precision 3072-token KV cache, runtime overhead and OS headroom.
    Only the bounded, audited Qwen3 configuration uses the operator-authorized
    four-GiB threshold. Unknown/larger models retain the conservative gate.
    """
    import re
    try:
        if model!="qwen3:4b": return OLLAMA_DEFAULT_RESERVE
        listed=[m for m in tags["models"] if isinstance(m,dict) and
                m.get("name",m.get("model"))==model]
        if len(listed)!=1 or running["models"]!=[]: return OLLAMA_DEFAULT_RESERVE
        record=listed[0];size=record["size"];digest=record["digest"]
        if type(size) is not int or not GIB<=size<=4*GIB or not isinstance(digest,str) or not re.fullmatch(r"[a-fA-F0-9]{64}",digest):
            return OLLAMA_DEFAULT_RESERVE
        info=show["model_info"]
        if info["general.architecture"]!="qwen3": return OLLAMA_DEFAULT_RESERVE
        count=info["general.parameter_count"]
        layers=info["qwen3.block_count"];heads=info["qwen3.attention.head_count_kv"]
        key=info["qwen3.attention.key_length"];value=info["qwen3.attention.value_length"]
        if any(type(x) is not int for x in (count,layers,heads,key,value)):
            return OLLAMA_DEFAULT_RESERVE
        if not (3_500_000_000<=count<=4_500_000_000 and 24<=layers<=48 and
                4<=heads<=16 and 64<=key<=256 and 64<=value<=256):
            return OLLAMA_DEFAULT_RESERVE
        kv=layers*heads*(key+value)*3072*2
        # Additional 1 GiB for compute/runtime and 1.5 GiB for the foreground
        # system; no credit for potential GPU offload, mappings or compression.
        quarter=GIB//4
        required=size+kv+5*GIB//2
        rounded=((required+quarter-1)//quarter)*quarter
        # The existing footprint calculation still bounds eligibility.  Four GiB
        # is the requested launch threshold, not a claim about peak RAM usage.
        if rounded<=11*GIB//2:
            return OLLAMA_OPERATOR_RESERVE
        return min(OLLAMA_DEFAULT_RESERVE,max(9*GIB//2,rounded))
    except (KeyError,TypeError,ValueError,AttributeError):
        return OLLAMA_DEFAULT_RESERVE

# Only status and bounded counts, never request/response content or identity.
OLLAMA_OUTCOME_COUNTS=("review_requests","proposal_requests","accepted","duplicate","rejected",
    "review_deferred","proposal_no_fit","proposal_invalid","proposal_rejected","proposal_seen","review_pending")
OLLAMA_OUTCOME_STATUS=("completed","resource_deferred","service_deferred","paused","deferred")
def remember_ollama_outcome(data,used,outcome):
    """Retain the last admitted run independently of later deferred plans."""
    if type(used) is not int or not 1<=used<=10:return
    try:
        if not isinstance(outcome,dict):outcome={}
        status=outcome.get("status")
        if status is None:status="completed" # returned by run, not a quality certificate
        if status not in OLLAMA_OUTCOME_STATUS:status="deferred"
        counters={k:v for k in OLLAMA_OUTCOME_COUNTS
                  if type(v:=outcome.get(k)) is int and 0<=v<=1000}
        atomic_json(Path(data)/"ollama-last-outcome.json",
            {"updated_at":time.time(),"status":status,"admitted":used,"counts":counters})
    except (OSError,ValueError,TypeError):
        pass

def record_ollama_post_request(data,running):
    """Observe later existing /api/ps metadata; no query or unload of our own.
    First sample, then first empty sample; never claim an exact unload instant.
    Associate by the physical request receipt timestamp, omit model identity.
    """
    if data is None or not isinstance(running,dict) or not isinstance(running.get("models"),list):return
    try:
        root=Path(data);receipt=root/"ollama-memory-observation.json"
        if receipt.is_symlink() or receipt.stat().st_size>4096:return
        m=json.loads(receipt.read_text(encoding="utf8"))
        stamp=m.get("updated_at");now=time.time()
        if type(stamp) not in (int,float) or not 0<=now-stamp<=86400:return
        path=root/"ollama-post-request.json"
        old={}
        try:
            if not path.is_symlink() and path.stat().st_size<=4096:old=json.loads(path.read_text(encoding="utf8"))
        except (OSError,ValueError,TypeError):pass
        if not isinstance(old,dict) or old.get("request_at")!=stamp:old={"request_at":stamp}
        empty=not running["models"]
        if "first" in old and (not empty or "empty" in old):return
        free=available_memory()
        sample={"t":now,"empty":empty,"available":free}
        if "first" not in old:old["first"]=sample
        if empty:old["empty"]=sample
        atomic_json(path,old)
    except (OSError,ValueError,TypeError,AttributeError):
        pass

def local_ollama_reserve(model,data=None):
    """No change to the model, context, quantization or server settings."""
    if os.name!="nt" or os.environ.get("GITHUB_ACTIONS")=="true":
        return OLLAMA_DEFAULT_RESERVE
    if model!="qwen3:4b": return OLLAMA_DEFAULT_RESERVE
    try:
        tags=_ollama_metadata("tags")
        show=_ollama_metadata("show",{"model":model})
        running=_ollama_metadata("ps")
        record_ollama_post_request(data,running)
        return estimate_ollama_reserve(model,tags,show,running)
    except (OSError,ValueError,TypeError,KeyError):
        return OLLAMA_DEFAULT_RESERVE

def clear_own_console_scrollback():
    """Clear only this client's console scrollback; never close a console or a file."""
    if os.name!="nt" or os.environ.get("GITHUB_ACTIONS")=="true":return False
    try:
        import ctypes,sys,msvcrt
        from ctypes import wintypes
        if not sys.stdout.isatty():return False
        # The handle belongs to this Python process, not a window search or
        # process selected by name. Microsoft documents ED 3 as scrollback only.
        handle=wintypes.HANDLE(msvcrt.get_osfhandle(sys.stdout.fileno()))
        kernel=ctypes.windll.kernel32
        kernel.GetConsoleMode.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
        kernel.SetConsoleMode.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        kernel.WriteConsoleW.argtypes=[wintypes.HANDLE,wintypes.LPCWSTR,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD),wintypes.LPVOID]
        mode=wintypes.DWORD()
        if not kernel.GetConsoleMode(handle,ctypes.byref(mode)):return False
        changed=mode.value|0x0001|0x0004
        if changed!=mode.value and not kernel.SetConsoleMode(handle,changed):return False
        try:
            seq="\x1b[3J"
            written=wintypes.DWORD()
            return bool(kernel.WriteConsoleW(handle,seq,len(seq),ctypes.byref(written),None) and written.value==len(seq))
        finally:
            if changed!=mode.value:kernel.SetConsoleMode(handle,mode.value)
    except (OSError,ValueError,TypeError,AttributeError,ImportError):
        return False


def relieve_console_memory(data,decision,windows=None,now=None):
    """One bounded relief attempt on a proven independent FLUX console.

    No RAM threshold change, model load, process termination or log deletion.
    A successful escape does not prove memory was freed; always measure again.
    Retry hourly only after a measured gain; stop on no gain or unsupported IO.
    """
    if not (os.name=="nt" if windows is None else windows) or os.environ.get("GITHUB_ACTIONS")=="true":return False
    stamp=time.time() if now is None else now
    data=Path(data)
    receipt=data/"console-scrollback-status.json"
    try:
        reasons=decision["reasons"];reserve=decision["ollama_reserve_bytes"]
        sample=decision["resources"];free=sample["available_memory_bytes"]
        if (not sample.get("windows") or decision["limits"]["proposals"]!=0 or
            not isinstance(reasons,list) or "windows_ollama_memory_reserve" not in reasons or
            not set(reasons)<={"windows_ollama_memory_reserve","moderate_memory_pressure"} or
            type(free) is not int or type(reserve) is not int or
            not 3*GIB<=free<reserve<OLLAMA_DEFAULT_RESERVE or
            not OLLAMA_MIN_RESERVE<=reserve):return False
        def read_small(path,limit):
            if path.is_symlink() or not path.is_file():raise ValueError("unverified local file")
            with path.open("rb") as f:raw=f.read(limit+1)
            if len(raw)>limit:raise ValueError("oversized local proof")
            return json.loads(raw.decode("utf-8-sig"))
        proof=read_small(data/"runtime-isolation-status.json",65536)
        if proof.get("runner")!="flux" or proof.get("parent_runner")!="independent_flux_task" or not 0<=stamp-float(proof["t"])<=1800:return False
        # Do not discard visual history unless an existing transcript is kept.
        log=data/"runner.log"
        if log.is_symlink() or not log.is_file() or log.stat().st_size<=0:return False
        latest=load(data)
        if not ollama_enabled(latest,data) or not enabled(latest,"innovation_evaluation"):return False
        if receipt.exists():
            prior=read_small(receipt,4096)
            if prior.get("status")!="gain" or not 3600<=stamp-float(prior["updated_at"]):return False
        before=available_memory()
        if type(before) is not int or before<3*GIB:return False
        if before>=reserve:return True
        # Persist an attempt before writing the escape to avoid repeated
        # attempts following interruption, power loss or unsupported consoles.
        atomic_json(receipt,{"status":"attempting","updated_at":stamp,"before":before})
        ok=clear_own_console_scrollback()
        if ok:time.sleep(.4)
        after=available_memory()
        status="unsupported" if not ok else "gain" if type(after) is int and after-before>=GIB//4 else "no_gain"
        atomic_json(receipt,{"status":status,"updated_at":stamp,"before":before,"after":after})
        return ok
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return False


def adaptive_budget(settings,resources,pending_evaluations=0,serial_ollama=False,ollama_reserve_bytes=None):
    """Effective limits for this stage. Never write the operator's settings."""
    result={k:settings[k] for k in LIMITS}
    result["workers"]=min(result["workers"],max(1,resources.get("cpu_count") or 1))
    reasons=[]
    free=resources.get("available_memory_bytes")
    if free is None:
        result.update(workers=1,batch=min(result["batch"],10),prototypes=min(result["prototypes"],2),proposals=min(result["proposals"],1))
        reasons.append("memory_measurement_unavailable")
    elif free<GIB:
        result.update(batch=0,prototypes=0,proposals=0)
        reasons.append("critical_memory_pressure")
    elif free<3*GIB:
        result.update(workers=1,batch=min(result["batch"],5),prototypes=min(result["prototypes"],1),proposals=0)
        reasons.append("low_available_memory")
    elif free<6*GIB:
        result.update(workers=min(result["workers"],2),batch=min(result["batch"],10),prototypes=min(result["prototypes"],2),proposals=min(result["proposals"],1))
        reasons.append("moderate_memory_pressure")
    load=resources.get("load_per_cpu")
    if load is not None and load>=1.0:
        result.update(workers=1,batch=min(result["batch"],5),prototypes=min(result["prototypes"],1),proposals=min(result["proposals"],1))
        reasons.append("cpu_load_high")
    if resources.get("windows"):
        pressure=windows_pressure(resources)
        if pressure:
            result.update(workers=1,batch=0,prototypes=0,proposals=0)
            reasons.append(pressure)
        elif resources.get("cpu_busy_fraction",0)>=0.85:
            result.update(workers=1,batch=min(result["batch"],5),prototypes=min(result["prototypes"],1),proposals=0)
            reasons.append("windows_cpu_high")
        else:
            # One heavy task at a time; the foreground PC retains responsiveness.
            result.update(workers=1,proposals=min(result["proposals"],1))
        reserve=OLLAMA_DEFAULT_RESERVE
        if serial_ollama and type(ollama_reserve_bytes) is int and OLLAMA_MIN_RESERVE<=ollama_reserve_bytes<=OLLAMA_DEFAULT_RESERVE:
            reserve=ollama_reserve_bytes
        if free is not None and free<reserve:
            result["proposals"]=0
            reasons.append("windows_ollama_memory_reserve")
    if pending_evaluations>=max(10,2*settings["batch"]):
        result["proposals"]=0
        reasons.append("evaluation_backpressure")
    if not enabled(settings,"innovation_evaluation"):
        result["proposals"]=0
        reasons.append("evaluation_disabled")
    if resources.get("disk_free_bytes",0)<2*GIB:
        result.update(batch=0,prototypes=0,proposals=0)
        reasons.append("low_disk")
    if not enabled(settings,"design_and_build"):
        result.update(batch=0,prototypes=0,proposals=0)
        reasons.append("operator_pause")
    result_report={"limits":result,"reasons":reasons,"pending_evaluations":pending_evaluations,
            "resources":resources,"configured_limits":{k:settings[k] for k in LIMITS},
            "operator_settings_modified":False}
    if resources.get("windows") and serial_ollama:
        result_report["ollama_reserve_bytes"]=reserve
    return result_report


def private_staging_root(state,root):
    """Single path contract for staging and recovery; no directories are created."""
    import hashlib
    state=Path(state).resolve()
    root=Path(root).resolve()
    target=state/"commerce-staging"
    location="data_directory"
    checkout=next((p for p in (state,*state.parents) if (p/".git").exists()),None)
    if state.is_relative_to(root) or checkout is not None:
        checkout=checkout or root
        if state==checkout or state==root:
            raise ValueError("external private data required")
        namespace=hashlib.sha256(os.path.normcase(str(state)).encode("utf8")).hexdigest()[:16]
        target=checkout.parent/(checkout.name+"-TITAN-PRIVATE")/namespace/"commerce-staging"
        location="external_checkout_sibling"
    if target.resolve()!=target or target.is_relative_to(root) or any((p/".git").exists() for p in (target,*target.parents)):
        raise ValueError("external private data required")
    return target,location

