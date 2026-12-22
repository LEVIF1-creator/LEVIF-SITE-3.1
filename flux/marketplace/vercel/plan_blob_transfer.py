"""Read-only plan from the real TITAN staging manifest. No cloud calls."""
import argparse,json,re,sys,zipfile
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from import_private_staging import validate_archive, MAX_ZIP

def read_json(path,limit=16_000_000):
    if path.is_symlink() or path.resolve()!=path or not path.is_file() or path.stat().st_size>limit:
        raise ValueError("invalid private input")
    return json.loads(path.read_text(encoding="utf-8"))

def plan(state):
    state=Path(state).absolute()
    if state.resolve()!=state or not state.is_dir() or any((p/".git").exists() for p in (state,*state.parents)):
        raise ValueError("external private TITAN-DATA required")
    objects=state/"commerce-staging"/"objects"
    if objects.resolve()!=objects or not objects.is_dir():raise ValueError("invalid staging directory")
    # Prefer the atomic transfer manifest next to the objects, including external legacy staging.
    snapshot=objects.parent/"delivery-staging.json"
    manifest=read_json(snapshot if snapshot.exists() or snapshot.is_symlink() else state/"delivery-staging.json")
    if manifest.get("schema")!=1 or manifest.get("commercial_release") is not False or manifest.get("payment_activation") is not False or not isinstance(manifest.get("items"),list):
        raise ValueError("invalid staging manifest")
    approval_path=state/"blob-transfer-approvals.json"
    approvals=read_json(approval_path) if approval_path.exists() else {"schema":1,"items":[]}
    if approvals.get("schema")!=1 or not isinstance(approvals.get("items"),list):raise ValueError("invalid approvals")
    approved=set()
    for x in approvals["items"]:
        if not isinstance(x,dict) or not isinstance(x.get("sku"),str) or not isinstance(x.get("sha256"),str):raise ValueError("invalid approval")
        if all(x.get(k) is True for k in ("cloud_transfer_authorized","privacy_review","ip_disclosure_review")):
            approved.add((x["sku"],x["sha256"]))
    seen=set(); entries=[]
    for x in manifest["items"]:
        if not isinstance(x,dict):raise ValueError("invalid manifest entry")
        if x.get("status")!="staged_exact_zip":continue
        sku,key=x.get("sku"),x.get("sha256")
        if not isinstance(sku,str) or not re.fullmatch(r"FLUX-[A-Z0-9-]{1,180}",sku) or sku in seen or not isinstance(key,str) or not re.fullmatch(r"[a-f0-9]{64}",key) or x.get("object_key")!="objects/"+key+".zip" or x.get("sale_enabled") is not False or x.get("commercial_review_required") is not True:
            raise ValueError("invalid staged entry")
        seen.add(sku)
        p=objects/(key+".zip")
        item={"sku":sku,"sha256":key,"object_key":"objects/"+key+".zip"}
        entries.append(item)
        if (sku,key) not in approved:
            item["status"]="awaiting_transfer_approval";continue
        try:
            if p.resolve()!=p or p.is_symlink():raise ValueError("redirected archive")
            validate_archive(p,key)
            item.update(status="ready",bytes=p.stat().st_size)
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile):
            # Never include paths or file contents in diagnostics.
            item["status"]="invalid_archive"
    return {"schema":1,"items":entries,"counts":dict(Counter(x["status"] for x in entries)),"commercial_release":False,"payment_activation":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("state");p.add_argument("--summary",action="store_true");a=p.parse_args()
    try:
        result=plan(a.state)
        if a.summary:result={k:v for k,v in result.items() if k!="items"}
        print(json.dumps(result,ensure_ascii=False))
    except (OSError,ValueError,TypeError,AttributeError):sys.exit("Transfer plan refused; check private staging and approvals.")
