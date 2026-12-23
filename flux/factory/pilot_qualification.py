"""Read-only proof of an exact generated utility, without transmitting its contents."""
import hashlib
import json
from pathlib import Path
import re
import stat
import time
import zipfile

PILOT_FILE=Path(__file__).with_name("qualification-pilot.json")
MAX_ARCHIVE=8*1024**2
MAX_SOURCE=256*1024
CHECKS=("expected_output","existing_output_protected","invalid_header_rejected","empty_input","input_protected","utf8_bom")
FLAGS=("runtime_fixture_passed","archive_integrity_passed","syntax_checked","privacy_screen_passed","documentation_present","license_file_present","windows_launcher")

def read(path,maximum):
    try:
        if path.is_symlink() or path.stat().st_size>maximum:return {}
        value=json.loads(path.read_text(encoding="utf-8-sig"))
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError,TypeError):return {}

def identity(p):
    s=p.stat()
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def receipt(state,now=None):
    """Report public identity, exact bytes and bounded boolean proof; no raw ZIP or source."""
    now=time.time() if now is None else now
    request=read(PILOT_FILE,4096)
    sku=request.get("sku");expected=request.get("sha256")
    if request.get("schema")!=1 or not isinstance(sku,str) or not re.fullmatch(r"FLUX-PY-INNOV-[A-F0-9]{64}",sku) or not isinstance(expected,str) or not re.fullmatch(r"[a-f0-9]{64}",expected):
        return None
    state=Path(state).resolve()
    root=state/"output"/"utilities"
    p=root/(sku+".zip")
    # Read only one specifically authorized public identity; never traverse symlinks.
    if root.resolve()!=root or p.resolve()!=p or not p.is_file():return None
    before=identity(p)
    if not 0<before[2]<=MAX_ARCHIVE:return None
    with p.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    result={"v":1,"kind":"pilot_review","t":int(now),"sku":sku,"sha256":digest,"bytes":before[2],"status":"digest_mismatch"}
    if digest!=expected:return result
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if len(names)>32 or len(names)!=len(set(n.casefold() for n in names)) or "app.py" not in names:return None
        if any(stat.S_ISLNK(i.external_attr>>16) for i in z.infolist()):return None
        app=z.getinfo("app.py")
        if not 0<app.file_size<=MAX_SOURCE:return None
        result["source_sha256"]=hashlib.sha256(z.read(app)).hexdigest()
    if identity(p)!=before:return None
    queue=read(state/"qualification-queue.json",2_000_000)
    entries=queue.get("items")
    matches=[x for x in entries if isinstance(x,dict) and x.get("sku")==sku] if isinstance(entries,list) else []
    result["status"]="evidence_pending"
    if len(matches)!=1:return result
    row=matches[0]
    if row.get("status")!="functional_candidate_business_review_required" or row.get("archive_digests")!=[digest] or row.get("sale_enabled") is not False:return result
    records=row.get("evidence")
    evidence=[x for x in records if isinstance(x,dict) and x.get("sha256")==digest and x.get("bytes")==before[2]] if isinstance(records,list) else []
    if len(evidence)!=1:return result
    e=evidence[0]
    result["flags"]=[e.get(k) is True for k in FLAGS]
    actual=e.get("runtime_checks")
    result["checks"]=[k in actual if isinstance(actual,list) else False for k in CHECKS]
    result["status"]="exact_technical_evidence"
    if identity(p)!=before:return None
    return result
