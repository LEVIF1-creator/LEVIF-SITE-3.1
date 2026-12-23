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

def exact_encrypted_receipt(state,sku,sha256,plain_bytes):
    """Read only the existing private ciphertext and immutable local receipt."""
    import factory_control
    try:
        private,_=factory_control.private_staging_root(state,Path(__file__).resolve().parents[2])
        root=private/"encrypted"
        if root.resolve()!=root:return {"cipher_status":"cipher_conflict"}
        ident=hashlib.sha256(json.dumps([sku,"v1",sha256],separators=(",",":")).encode()).hexdigest()
        file=ident+".fluxenc";object_path=root/file;receipt_path=root/(ident+".json")
        if not receipt_path.exists() and not object_path.exists():return {"cipher_status":"cipher_pending"}
        if not receipt_path.is_file() or receipt_path.resolve()!=receipt_path or not object_path.is_file() or object_path.resolve()!=object_path:
            return {"cipher_status":"cipher_conflict"}
        proof=read(receipt_path,8192);before=identity(object_path);receipt_before=identity(receipt_path)
        cipher_hash=proof.get("encryptedSha256")
        if (set(proof)!={"format","sku","version","sha256","encryptedSha256","bytes","file","paymentEnabled"} or
            proof.get("format")!="FLUXENC1" or proof.get("sku")!=sku or proof.get("version")!="v1" or proof.get("sha256")!=sha256 or
            not isinstance(cipher_hash,str) or not re.fullmatch(r"[a-f0-9]{64}",cipher_hash) or proof.get("file")!=file or proof.get("paymentEnabled") is not False or
            proof.get("bytes")!=plain_bytes+36 or before[2]!=plain_bytes+36 or not 0<plain_bytes<=MAX_ARCHIVE):
            return {"cipher_status":"cipher_conflict"}
        with object_path.open("rb") as f:
            if f.read(8)!=b"FLUXENC1":return {"cipher_status":"cipher_conflict"}
            f.seek(0)
            if hashlib.file_digest(f,"sha256").hexdigest()!=cipher_hash:return {"cipher_status":"cipher_conflict"}
        if identity(object_path)!=before or identity(receipt_path)!=receipt_before or read(receipt_path,8192)!=proof:
            return {"cipher_status":"cipher_conflict"}
        # The existing staging code writes this receipt only after GCM readback.
        # This check independently verifies receipt identity and ciphertext SHA.
        return {"cipher_status":"exact_local_receipt","cipher_sha256":cipher_hash,"cipher_bytes":before[2]}
    except (OSError,ValueError,TypeError):
        return {"cipher_status":"cipher_unavailable"}

def source_provenance(state,sku,source):
    """Prove provenance against the exact admitted contract, without executing the app."""
    import ast,sqlite3,sys
    from contextlib import closing
    evidence={"stdlib_only":False,"compiler_match":False,"approved_contract":False}
    try:
        tree=ast.parse(source.decode("utf8"))
        imports=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):imports.extend(x.name.split(".")[0] for x in node.names)
            elif isinstance(node,ast.ImportFrom):
                if node.level or not node.module:return evidence
                imports.append(node.module.split(".")[0])
        evidence["stdlib_only"]=all(name in sys.stdlib_module_names for name in imports)
        db_path=state/"titan-queue.db"
        if db_path.resolve()!=db_path or not db_path.is_file():return evidence
        key=sku.removeprefix("FLUX-PY-INNOV-").lower()
        with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            row=db.execute("SELECT id,contract,status FROM innovation_needs WHERE id=?",(key,)).fetchone()
        if not row or row[0]!=key or row[2]!="design_approved" or len(row[1])>32768:return evidence
        import titan_innovation,build_utilities
        spec=json.loads(row[1])
        if not isinstance(spec,dict) or spec.get("kind") not in titan_innovation.COMPILERS:return evidence
        definition=titan_innovation.COMPILERS[spec["kind"]](spec)
        header,columns,fixture,expected,body=definition
        # The compiler is a repository-owned static generator; no model code runs.
        evidence["approved_contract"]=True
        evidence["compiler_match"]=build_utilities.source(header,columns,body).encode("utf8")==source
    except (OSError,ValueError,TypeError,AttributeError,KeyError,sqlite3.Error,SyntaxError,ImportError):
        pass
    return evidence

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
        source=z.read(app)
        result["source_sha256"]=hashlib.sha256(source).hexdigest()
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
    result.update(exact_encrypted_receipt(state,sku,digest,before[2]))
    result["provenance"]=source_provenance(state,sku,source)
    sales=read(state/"sales-status.json",2_000_000)
    encryption=sales.get("encrypted_staging")
    counts=encryption.get("counts") if isinstance(encryption,dict) else None
    if isinstance(counts,dict):
        result["cipher_batch"]=[v if type(v:=counts.get(k,0)) is int and 0<=v<=10_000_000 else None
                                for k in ("encrypted","verified_existing","queued","deferred")]

    if identity(p)!=before:return None
    return result

