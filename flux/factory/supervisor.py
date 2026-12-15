"""Refresh approved factory files from a single GitHub revision before each cycle."""
import ast, json, os, subprocess, sys, time, urllib.request, re
from pathlib import Path
HERE=Path(__file__).resolve().parent
STATE=Path(os.environ.get("FLUX_TITAN_DATA",str(HERE.parents[1]/"TITAN-DATA")))
FILES=("factory.py","build_python.py","build_web.py","build_make.py","build_apps.py","apps_205_240.py","build_utilities.py")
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
    while True:
        try:
            print("FLUX revision:",sync(),flush=True)
        except Exception as e:
            print("Sync unavailable; production paused:",e,flush=True)
            time.sleep(300);continue
        try:
            subprocess.run([sys.executable,str(HERE/"factory.py"),"--progressive"],check=True,timeout=3600)
        except (subprocess.SubprocessError,OSError) as e:
            print("Production error:",e,flush=True)
        time.sleep(300)
if __name__=="__main__": main()
