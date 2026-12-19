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
