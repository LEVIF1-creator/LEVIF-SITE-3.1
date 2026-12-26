"""Refresh approved factory files from a single GitHub revision before each cycle."""
import ast, json, os, subprocess, sys, time, urllib.request, urllib.error, re
from pathlib import Path
HERE=Path(__file__).resolve().parent
STATE=Path(os.environ.get("FLUX_TITAN_DATA",str(HERE.parents[1]/"TITAN-DATA")))
FILES=("factory.py","build_python.py","build_web.py","build_make.py","build_apps.py","apps_205_240.py","build_utilities.py",
       "titan_build.py","titan_capacity.py","titan_design.py","titan_discovery.py",
       "titan_innovation.py","titan_intelligence.py","titan_local_design.py","standalone_format.py","standalone_web.py","format_registry.py",
       "titan_objects.py","titan_queue.py","titan_release_gate.py","titan_storage.py",
       "titan_unique.py","test_titan_discovery.py","test_titan_innovation.py",
       "test_titan_intelligence.py","test_titan_objects.py","test_titan_queue.py","factory_desktop.py","test_factory_desktop.py","factory_control.py","test_factory_control.py","python_runtime.py")
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"LEVIF-TITAN-Factory"})
    with urllib.request.urlopen(req,timeout=30) as r:
        data=r.read(8_000_001)
    if len(data)>8_000_000: raise ValueError("file too large")
    return data
def sync():
    revision=json.loads(get("https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/commits/main"))["sha"]
    if not re.fullmatch("[0-9a-f]{40}",revision): raise ValueError("invalid revision")
    folder=STATE/"runtime"/revision
    folder.mkdir(parents=True,exist_ok=True)
    # Keep factory scripts in their original location so ROOT resolution remains correct.
    payload={}
    for name in FILES:
        raw=get("https://raw.githubusercontent.com/LEVIF1-creator/LEVIF-SITE-3.1/"+revision+"/flux/factory/"+name)
        ast.parse(raw.decode("utf-8-sig"),filename=name)
        payload[name]=raw
    for name,raw in payload.items():
        (folder/name).write_bytes(raw)
    for name,raw in payload.items():
        tmp=HERE/(name+".sync")
        tmp.write_bytes(raw);tmp.replace(HERE/name)
    return revision
def main():
    STATE.mkdir(parents=True,exist_ok=True)
    if os.name=="nt" and (HERE/"python_runtime.py").is_file():
        import python_runtime
        delegated=python_runtime.handoff(STATE,HERE.parents[1],Path(__file__),sys.argv[1:])
        if delegated is not None:return delegated
    while True:
        try:
            print("FLUX revision:",sync(),flush=True)
        except (urllib.error.URLError,TimeoutError) as e:
            # Downloads are completed before any live file is changed.
            if not all((HERE/name).is_file() for name in FILES):
                print("Offline; complete local runtime missing",flush=True)
                time.sleep(300);continue
            print("Sync unavailable; using existing local runtime:",type(e).__name__,flush=True)
        except Exception as e:
            print("Invalid update; production paused:",type(e).__name__,flush=True)
            time.sleep(300);continue
        try:
            subprocess.run([sys.executable,str(HERE/"factory.py"),"--progressive"],check=True,timeout=3600)
        except (subprocess.SubprocessError,OSError) as e:
            print("Production error:",e,flush=True)
        time.sleep(300)
if __name__=="__main__": raise SystemExit(main())
