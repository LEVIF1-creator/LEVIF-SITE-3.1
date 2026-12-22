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
def defaults():
    return {"schema":1,"paused":False,"modules":{k:True for k in MODULES},
            "ollama":"auto",**{k:v[2] for k,v in LIMITS.items()},"updated_at":0}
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
    for key,(low,high,default) in LIMITS.items():
        value=raw.get(key,default)
        if type(value) is not int or not low<=value<=high:raise ValueError("invalid limit")
        result[key]=value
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

def resource_snapshot(data):
    import shutil
    cpus=max(1,os.cpu_count() or 1)
    try:load=os.getloadavg()[0]/cpus
    except (OSError,AttributeError):load=None
    return {"available_memory_bytes":available_memory(),"cpu_count":cpus,
            "load_per_cpu":load,"disk_free_bytes":shutil.disk_usage(data).free}

def adaptive_budget(settings,resources,pending_evaluations=0):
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
    return {"limits":result,"reasons":reasons,"pending_evaluations":pending_evaluations,
            "resources":resources,"configured_limits":{k:settings[k] for k in LIMITS},
            "operator_settings_modified":False}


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
