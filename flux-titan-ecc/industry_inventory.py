"""Read-only inventory of existing TITAN production queue."""
import json
from pathlib import Path
import argparse

def inventory(root):
    root=Path(root).resolve()
    q=json.loads((root/"production-queue.json").read_text(encoding="utf-8"))
    rows=[]
    for lot in q["lots"]:
        for lane,meta in lot["lanes"].items():
            script=meta.get("script")
            p=(root/script).resolve() if script else None
            rows.append({"lot":lot["id"],"lane":lane,"script":script,"script_present":bool(p and p.is_relative_to(root) and p.is_file()),"artifact":meta.get("artifact"),"count":meta.get("count"),"status":lot.get("status")})
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("industry_root")
    a=p.parse_args()
    print(json.dumps(inventory(a.industry_root),indent=2))
