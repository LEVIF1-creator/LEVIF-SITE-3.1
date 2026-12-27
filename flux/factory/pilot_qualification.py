"""Read-only proof of an exact generated utility, without transmitting its contents."""
import hashlib
import json
import logging
from pathlib import Path
import re
import stat
import subprocess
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

# These ledgers contain immutable archive-bound receipts, not configuration.
# A missing ledger can be initialized; an existing unreadable ledger cannot.
MAX_RECEIPT_LEDGER_BYTES=8*1024**2

def valid_receipt_records(products):
    return (isinstance(products,dict) and
            all(isinstance(name,str) and bool(name) and isinstance(record,dict)
                for name,record in products.items()))

def receipt_ledger(path,revision,allow_missing=False):
    path=Path(path).absolute()
    def unique_pairs(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError("duplicate receipt key")
            result[key]=value
        return result
    def reject_constant(value):
        raise ValueError("nonfinite receipt value")
    try:
        if path.is_symlink() or path.resolve()!=path:return None
        try:before=path.lstat()
        except FileNotFoundError:
            return {"revision":revision,"products":{}} if allow_missing else None
        if not stat.S_ISREG(before.st_mode) or not 0<before.st_size<=MAX_RECEIPT_LEDGER_BYTES:return None
        with path.open("rb") as stream:raw=stream.read(MAX_RECEIPT_LEDGER_BYTES+1)
        if len(raw)!=before.st_size or len(raw)>MAX_RECEIPT_LEDGER_BYTES:return None
        after=path.lstat()
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):return None
        value=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique_pairs,parse_constant=reject_constant)
        if not isinstance(value,dict) or set(value)!={"revision","products"} or type(value["revision"]) is not int or value["revision"]!=revision or not valid_receipt_records(value["products"]):return None
        return value
    except (OSError,ValueError,TypeError,RuntimeError,RecursionError):return None

def write_receipt_ledger(path,revision,products):
    import factory_control
    path=Path(path).absolute()
    # Do not publish a file this same bounded reader could no longer read.
    if type(revision) is not int or not valid_receipt_records(products):return False
    value={"revision":revision,"products":products}
    try:
        raw=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False).encode("utf8")
        if len(raw)>MAX_RECEIPT_LEDGER_BYTES:return False
        existing=receipt_ledger(path,revision,allow_missing=True)
        if existing is None or not existing["products"].keys()<=products.keys():return False
        factory_control.atomic_json(path,value)
        return True
    except (OSError,ValueError,TypeError,RuntimeError,RecursionError):return False


def identity(p):
    s=p.stat()
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def exact_encrypted_receipt(state,sku,sha256,plain_bytes,version="v1"):
    """Read only the existing private ciphertext and immutable local receipt."""
    import factory_control
    if version not in ("v1","legacy-safe2","legacy-fast3","legacy-pro3"):return {"cipher_status":"cipher_conflict"}
    try:
        private,_=factory_control.private_staging_root(state,Path(__file__).resolve().parents[2])
        root=private/"encrypted"
        if root.resolve()!=root:return {"cipher_status":"cipher_conflict"}
        ident=hashlib.sha256(json.dumps([sku,version,sha256],separators=(",",":")).encode()).hexdigest()
        file=ident+".fluxenc";object_path=root/file;receipt_path=root/(ident+".json")
        if not receipt_path.exists() and not object_path.exists():return {"cipher_status":"cipher_pending"}
        if not receipt_path.is_file() or receipt_path.resolve()!=receipt_path or not object_path.is_file() or object_path.resolve()!=object_path:
            return {"cipher_status":"cipher_conflict"}
        proof=read(receipt_path,8192);before=identity(object_path);receipt_before=identity(receipt_path)
        cipher_hash=proof.get("encryptedSha256")
        if (set(proof)!={"format","sku","version","sha256","encryptedSha256","bytes","file","paymentEnabled"} or
            proof.get("format")!="FLUXENC1" or proof.get("sku")!=sku or proof.get("version")!=version or proof.get("sha256")!=sha256 or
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

# The 11 specifically selected professional pilot source identities are public
# catalogue SKUs/hashes. Revised ZIPs, receipts and proofs remain private.
PILOT_ENCRYPTION_TARGETS={
    "FLUX-PY-INNOV-1B8895B0A4E999F326B89B398D370A5A22DBC38DC73886D8A1F5AC3B57A90E06":"08f07684e265228fdd6a9e47472c98695e0378fb0f0fbde205c29d9bf0df5ac9",
    "FLUX-PY-INNOV-1EE6F0AD7289660496C33D16A2EEDFF2A180193DB41F91F0AB34E9ADFB29F078":"a837d04dcae9ad0009723b0f8565db6b1299fd2a52707e726a73c77a43c2a15f",
    "FLUX-PY-INNOV-39599DF5C149615495BA7399C5DF8A8F512B1D79823E43AFD64FEC17800A8D41":"963ece862f7a1b76cc90fe1ce06638caa71b3130bc6135491edd543d6c2e4828",
    "FLUX-PY-INNOV-5EAEA0D60A2962183A5EA1C97F70ECF39505A323F3D3161F571ADA5AE785EE75":"ca5c54dfc3d281f790899bba789e4bfb42765adbc4b2068f7c008a68b795cd41",
    "FLUX-PY-INNOV-7AA0147652F3ADC9784350421B78E7901B47B68CB55CFE7F60FE494810889F2F":"8d1b534de6e062f7483c885d770247b567dab32a7343a12437751f6c0a5abf13",
    "FLUX-PY-INNOV-7FF9179E6BB58195E2EB6AB948C6DCEAF9BFE7A364AE5579EBA7C7FD4DF648E4":"ad4b4802fd22159ba7730433b58030e5b788a7af5bf8048a8b908f7cc9fe74ff",
    "FLUX-PY-INNOV-948DD95D2DE41BC6979EF0D1885696AA2306DB850A0B11EE62C1CFC1487A19D6":"b4c4da7fdec7ce0c1085b7f8699aba88f4297703148036016bd68b9546a43ba3",
    "FLUX-PY-INNOV-A87D57B9F35FFDF05643E531C0FB5551B783648A94A0CD1699F8D611FEB84E89":"4811d4188c2ab01abe6c39d8ea55a1e5adee57a2c5d87d0086fa1fdceaead511",
    "FLUX-PY-INNOV-C14E4E8AB944C8D5402B72FC23156B9DD9BB32079758308D2B8E1EEF6A7780DD":"00e3f71d734cc1fd2e09d6bed075f0f22b5821e4a4941f43454d116aab9978bf",
    "FLUX-PY-INNOV-E8FE476E5A4B787D39EF75D31B2DD112967A6CC98CF6FDB24D80EABA141B4CD4":"c9b002d8795973424834e16ea41b2a071212be1ce07f54c685a821189af0e8ea",
    "FLUX-PY-INNOV-F17B125BE9415CFB6308F09F796309E4AF133208F33AA66053A5281A48366573":"237adf421c7a81fceaa240d39f1ca84f27f7efe726b2caa2b165009801494355",
}
PILOT_GCM_MAX_AGE=7*86400
PILOT_REVISION_VERSIONS=("legacy-safe2","legacy-fast3","legacy-pro3")

def pilot_plain_candidate(target,sku,version,digest,source):
    """Match the exact current conditioned version, source lineage and ZIP digest."""
    import io
    import archive_key_windows as keys
    import legacy_titan_qualification as legacy
    original=PILOT_ENCRYPTION_TARGETS.get(sku)
    if original is None or version not in PILOT_REVISION_VERSIONS or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest) or digest==original:return None
    try:
        # A previous-version fallback is not the selected current pilot.
        versions=[legacy.revision_for(p) for p in legacy.PROFILES.values() if p.get("sku")==sku]
        if len(versions)>1 or version!=(versions[0] if versions else "legacy-safe2"):return None
        target=keys.private_path(target)
        path=keys.private_path(target.parent/"legacy-titan-revisions"/(sku+"-"+version+".zip"))
        if path!=keys.private_path(source):return None
        raw=keys.bounded(path,MAX_ARCHIVE)
        if not 0<len(raw)<=MAX_ARCHIVE or hashlib.sha256(raw).hexdigest()!=digest:return None
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names=z.namelist()
            if len(names)>64 or len(names)!=len(set(n.casefold() for n in names)):return None
            member=z.getinfo("FLUX-FILIATION.json")
            if not 0<member.file_size<=4096:return None
            lineage=json.loads(z.read(member))
            if not isinstance(lineage,dict) or lineage.get("sku")!=sku or lineage.get("revision")!=version or lineage.get("original_sha256")!=original or lineage.get("payment_enabled") is not False:return None
            app=z.getinfo("app.py")
            if not 0<app.file_size<=MAX_SOURCE*2 or hashlib.sha256(z.read(app)).hexdigest()!=lineage.get("candidate_source_sha256"):return None
        return len(raw)
    except (OSError,ValueError,TypeError,AttributeError,KeyError,zipfile.BadZipFile,RuntimeError):return None

def pilot_encryption_id(sku,version,digest):
    return hashlib.sha256(json.dumps([sku,version,digest],separators=(",",":")).encode()).hexdigest()

def record_pilot_encryption(state,target,sku,version,digest,source,receipt,now=None):
    """Only invoked after existing V14 GCM readback succeeded. Local ledger only."""
    import archive_key_windows as keys
    try:
        if sku not in PILOT_ENCRYPTION_TARGETS:return False
        plain=pilot_plain_candidate(target,sku,version,digest,source)
        if plain is None:return False
        if not isinstance(receipt,dict) or set(receipt)!={"format","sku","version","sha256","encryptedSha256","bytes","file","paymentEnabled"} or receipt.get("format")!="FLUXENC1" or receipt.get("sku")!=sku or receipt.get("version")!=version or receipt.get("sha256")!=digest or receipt.get("paymentEnabled") is not False or receipt.get("file")!=pilot_encryption_id(sku,version,digest)+".fluxenc" or receipt.get("bytes")!=plain+36:return False
        cipher=exact_encrypted_receipt(state,sku,digest,plain,version=version)
        if cipher.get("cipher_status")!="exact_local_receipt" or cipher.get("cipher_sha256")!=receipt.get("encryptedSha256") or cipher.get("cipher_bytes")!=receipt.get("bytes"):return False
        stamp=int(time.time() if now is None else now)
        if stamp<=0:return False
        path=keys.private_path(Path(target)/"pilot-revision-encryption.json")
        ledger=receipt_ledger(path,1,allow_missing=True)
        if ledger is None:return False
        records=ledger["products"]
        ident=pilot_encryption_id(sku,version,digest)
        if ident not in records and len(records)>=len(PILOT_ENCRYPTION_TARGETS)*len(PILOT_REVISION_VERSIONS):return False
        records[ident]={"sku":sku,"version":version,"original_sha256":PILOT_ENCRYPTION_TARGETS[sku],
            "candidate_sha256":digest,"cipher_sha256":cipher["cipher_sha256"],"cipher_bytes":cipher["cipher_bytes"],
            "plain_bytes":plain,"gcm_verified_at":stamp,"payment_enabled":False,"delivery_authorized":False}
        return write_receipt_ledger(path,1,records)
    except (OSError,ValueError,TypeError,AttributeError,KeyError,RuntimeError,OverflowError):return False

def pilot_encryption_batch(state,target,candidates,now=None):
    """Only bounded exact revisions already verified by the current packaging lane."""
    import archive_key_windows as keys
    now=int(time.time() if now is None else now)
    if not isinstance(candidates,(list,tuple)) or len(candidates)>len(PILOT_ENCRYPTION_TARGETS):return None
    ordered=list(PILOT_ENCRYPTION_TARGETS)
    if any(not isinstance(row,(list,tuple)) or len(row)!=4 or row[0] not in PILOT_ENCRYPTION_TARGETS for row in candidates):return None
    if len({row[0] for row in candidates})!=len(candidates):return None
    path=keys.private_path(Path(target)/"pilot-revision-encryption.json")
    ledger=receipt_ledger(path,1,allow_missing=True)
    records={} if ledger is None else ledger["products"]
    conditioned=gcm=0
    for sku,version,digest,source in candidates:
        plain=pilot_plain_candidate(target,sku,version,digest,source)
        if plain is None:continue
        bit=1<<ordered.index(sku);conditioned|=bit
        q=records.get(pilot_encryption_id(sku,version,digest),{})
        t=q.get("gcm_verified_at")
        if (q.get("sku")!=sku or q.get("version")!=version or q.get("original_sha256")!=PILOT_ENCRYPTION_TARGETS[sku]
            or q.get("candidate_sha256")!=digest or q.get("plain_bytes")!=plain or q.get("payment_enabled") is not False
            or q.get("delivery_authorized") is not False or type(t) is not int or not 0<=now-t<=PILOT_GCM_MAX_AGE):continue
        cipher=exact_encrypted_receipt(state,sku,digest,plain,version=version)
        if (cipher.get("cipher_status")=="exact_local_receipt" and cipher.get("cipher_sha256")==q.get("cipher_sha256")
            and cipher.get("cipher_bytes")==q.get("cipher_bytes")):gcm|=bit
    return {"v":1,"kind":"pilot_revision_encryption","t":now,"expected":len(ordered),
            "conditioned":conditioned.bit_count(),"gcm_verified":gcm.bit_count(),
            "conditioned_mask":conditioned,"gcm_mask":gcm,"payment_enabled":False,"delivery_authorized":False}

def pilot_encryption_heartbeat(state,now=None):
    """Enum/count-only proof; no private paths, digests or secrets leave the PC."""
    now=int(time.time() if now is None else now)
    sales=read(Path(state)/"sales-status.json",2_000_000)
    encrypted=sales.get("encrypted_staging")
    if not isinstance(encrypted,dict) or encrypted.get("status")!="local_preparation_complete":return None
    r=encrypted.get("pilot_revisions")
    if not isinstance(r,dict) or set(r)!={"v","kind","t","expected","conditioned","gcm_verified","conditioned_mask","gcm_mask","payment_enabled","delivery_authorized"}:return None
    n=len(PILOT_ENCRYPTION_TARGETS)
    if r.get("v")!=1 or r.get("kind")!="pilot_revision_encryption" or r.get("expected")!=n or r.get("payment_enabled") is not False or r.get("delivery_authorized") is not False:return None
    if any(type(r.get(k)) is not int for k in ("t","conditioned","gcm_verified","conditioned_mask","gcm_mask")):return None
    if not 0<=now-r["t"]<=7200 or not 0<=r["gcm_mask"]<=r["conditioned_mask"]<(1<<n) or r["gcm_mask"]&~r["conditioned_mask"] or r["conditioned"]!=r["conditioned_mask"].bit_count() or r["gcm_verified"]!=r["gcm_mask"].bit_count():return None
    return r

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
        if spec["kind"] in ("histogram","sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost"):
            with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
                if not titan_innovation.capability_verified(db,key,spec,definition):return evidence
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


# Genuine, previously published systems: exact immutable archive identities.
# This is a technical acceptance receipt, not a licence, release or sale approval.
PRODUCT_QUALITY_REVISION=1
PRODUCT_PROFILES=(
    ('basket','ECOM-BASKET-LINE-RECONCILIATION','1B8895B0A4E999F326B89B398D370A5A22DBC38DC73886D8A1F5AC3B57A90E06','08f07684e265228fdd6a9e47472c98695e0378fb0f0fbde205c29d9bf0df5ac9'),
    ('asn','LOGISTICS-ASN-SCAN-RECONCILIATION','F17B125BE9415CFB6308F09F796309E4AF133208F33AA66053A5281A48366573','237adf421c7a81fceaa240d39f1ca84f27f7efe726b2caa2b165009801494355'),
    ('promotion','ECOM-PROMOTION-MARGIN','E8FE476E5A4B787D39EF75D31B2DD112967A6CC98CF6FDB24D80EABA141B4CD4','c9b002d8795973424834e16ea41b2a071212be1ce07f54c685a821189af0e8ea'),
    ('dormant', 'LOGISTICS-DORMANT-STOCK', 'C2C064F7B27B124870F96E345DDE503EFFCDCEE007DDBA056F2C32688920A7DB', 'c06b91af80c6943a17bb27ab96d5b844f6d9196c71298f947cd19d03e1c967ec'),
    ('delivery', 'ECOM-DELIVERY-PROMISE-RISK', '442A13F9A60F00B6461C6A29B30B889206791E6EEAE54EB2DCA6D7614396A5DD', 'ae7ada3c3f0aea9f10cb6b24ccef2d244f6a4da1c126043464f1b2e09d37b21d'),
    ('returns', 'ECOM-RETURN-REASON-RATE', '08767E49455CF0B6E644ED2BBBD2C76DFCB7EA96A52DFE6CF7868FF81F9A2ACA', '4ec2385ea016596a0f6f681c4a76c7f376e4598092137e65f591426d3d39eb87'),
    ('variables', 'TRANSLATION-PLACEHOLDER-PARITY', 'FB72225E732715D0E8C1D58799AEE8509BB37FDB529FBEC24E7ACEA1888CF380', 'c2c0e7c184e73ab245123758602b6d72e1fc206195eda29f85beb0e3fb6492aa'),
    ('numbers', 'TRANSLATION-NUMBER-PARITY', '25BDF0B064DFCB0A12C8438CD9DCB2B67741444309811DE441F51525F6EACF4A', 'bd6f214a3402485bd7c138339043f754a71dbac68984ce1cc5475cdad3a6b0c5'),
    ('repetitions', 'TRANSLATION-REPETITION-CONSISTENCY', '6D38C5E48087A6FB71A2F685A860BD32562958FB6263D100839442EF4DDAB3BE', '3017c083f1a234cacf3123c46f554aa464f4ce69a81536ed11d328040a0f4930'),
    ('retail', 'RETAIL-COMPARABLE-WEEKDAY-MEDIAN', '2014653CC161551DE19F9267463A350C3C9CABEC93F0D9ABF70C16F822B310E1', 'e6fd53d941c245e0d15444dc9b397c8bd5412794797048c7439146079b15e14e'),
    ('paid_orders', 'ECOM-PAID-ORDER-PREPARATION', 'CE561F12D9EFB8A38B9996A381C189803BCEEBB2309AEDFE9409074A4CEF1F11', '22dff93c08accedde5cbae749fa429a79ac58ccbb523c6ece8cc202b3bbc052a'),
    ('sellable_stock', 'ECOM-SELLABLE-STOCK-RECONCILIATION', 'B45FDAE24038EFA5D13423A811EDD715F1D37E637C6B5047549F61B035D31BAA', '130dd231fab0e7eac0982d21491c423b0d1a25549badf581148fd72dadd86c3c'),
    ('replenishment', 'LOGISTICS-NET-REPLENISHMENT', '7CE5B56C72671DD656A0A52698AA7BFB9C2BD77A1852E8932E682D236F232FC3', '1e507c2227dcae640246073d5de7ee4153694aa89bdfc0eff162e93bb54be886'),
    ('dock', 'LOGISTICS-DOCK-OVERLAP', '0E824210E88E74018EF0C69EDEF54FB0E83C4747EB361A2EAF39E2BA0481049D', '1c811f19478ac99cb2b495d3efa2e4f3b2e87413530ce0a07a75e3687c7cdfd4'),
    ('otif', 'LOGISTICS-OTIF-BY-CARRIER', '3A499A493C6F1B86EE12D44951C0031AF2E226215312FCB388216A9B02454852', '67eb701326a48b67e67eca4b76ca0077863db08290d5e12344b81900b8120cd7'),
    ('refund', 'ECOM-REFUND-REVIEW', '8B4510BAB71DD008F25017EE38501A85EC6FECE0451EDE47E4199FF12D55E36E', '1b4f372d8eab81d89f8263cfb537c7be1829707fdd217fdd44706fab6e875dd8'),
    ('conversion', 'ECOM-CONVERSION-DROP', '9A9096052E4FECFD85A45536629E630AD203EDF648A81B0A220D1CD7C29C18D3', '135f6e4a85220e3ca82786cf3a899c01416a586e536066533a55d596193a5895'),
    ('reverse', 'TRANSLATION-REVERSE-WORKDAY-SCHEDULE', 'EC77FDF3C8425185FE16FE5C86C65E2C47E0D14CF59434AB30E29DDE48500EB6', None),
    ('facing', 'RETAIL-SHELF-FACING-CAPACITY', '7FF9179E6BB58195E2EB6AB948C6DCEAF9BFE7A364AE5579EBA7C7FD4DF648E4', None),
    ('waves', 'LOGISTICS-PICK-WAVE-CAPACITY', '8E84C98907CCCF6308FA07376BE3C97C0A34A9D884E4EB7AF6CC05ACE1E4E9F5', None),
    ('density', 'PRINT-EFFECTIVE-IMAGE-DENSITY', '04D2CFFE68C92BB590F5ABBB4A8DA0CD3919FAA34C6C214AFB1D48BCBFAF0B1B', None),
    ('quotes', 'SALES-QUOTE-LINE-VERSION-DIFF', '0CE5BE0A640BDB0AA9E987FEE1AE43C8F0C0969DB4B008AB8C527E99D97FFC1E', None),
    ('waitlist', 'SERVICE-WAITLIST-SLOT-MATCH', 'EDAA564156521536F3E1B46FAF39574261608D3FC64F85EEED105346FFD4EF56', None),
    ('portfolio','SALES-SECTOR-PORTFOLIO-ALLOCATION','BE5869EA0441AFA4A1683BDF2907E2EA7DFE7E23C71C34FA972B417613B7E741',None),
    ('buffer','SERVICE-CABIN-BUFFER-AUDIT','BAAB2E0472872EA9A58CF2C880789AD1906321222B19AE65E140DDE6D8FA3ABD',None),
    ('followup','SALES-FOLLOWUP-DRAFT-SCHEDULE','49B715B80FA05665ED40559C1062316EF6D38AD8FE16CE1DB8E3B8ECF56BA44E',None),
    ('carton_fit', 'LOGISTICS-CARTON-DIMENSION-MATCH', '5F1214F11CBFADA301004696DE2D98369BE01E8D21E8031C0D4F1FD1321440F9', None),
    ('tag_structure', 'TRANSLATION-SIMPLE-TAG-STRUCTURE', 'A9AEFA1676C60A8747FC045D78B049224A525364B64DB48479EB0A1D2239FE8E', None),
    ('cycle_round', 'LOGISTICS-CYCLE-COUNT-ROUND', '082024805524F2E8C50EC0E20E16DDB5DC698A2215104CF89AE37867FB5AD98A', None),
    ('fefo', 'LOGISTICS-FEFO-LOT-ALLOCATION', '34FDCAA5AA2A849E655DD2CA8501DF7F233DB8066AC7F506A28F4045FA2C81E9', None),
    ('memory', 'TRANSLATION-APPROVED-MEMORY', '5EAEA0D60A2962183A5EA1C97F70ECF39505A323F3D3161F571ADA5AE785EE75', None),
    ('order_match', 'SALES-QUOTE-ORDER-RECONCILIATION', '6B067D0892B06D97A3B8021C188063C44C869C054ABE2325BD193F5EAA65D2CA', None),
    ('support_ledger', 'LOGISTICS-RETURNABLE-SUPPORT-LEDGER', 'BC0C0740307BFD1DD1BF763982DED0FAC347F32432006FCBFA271ECFCAC780E3', None),
    ('coverage', 'TRANSLATION-LINGUISTIC-COVERAGE', 'D9523524394B1A2CE5485764D67951E0263974E8A2D260F824DF75AD79DC0796', None),
    ('print_reserve', 'PRINT-SHEET-RESERVE-ALLOCATION', 'A87D57B9F35FFDF05643E531C0FB5551B783648A94A0CD1699F8D611FEB84E89', None),
    ('rental_group', 'RENTAL-GROUP-DUAL-CAPACITY', 'C81F603E19578A986A1263E1D77AD0631F686B3C762EC89F668F0F604D3EF065', None),
    ('budget_lot', 'CONSTRUCTION-LOT-COST-PROJECTION', '948DD95D2DE41BC6979EF0D1885696AA2306DB850A0B11EE62C1CFC1487A19D6', None),
    ('bid_scope', 'ARCHITECTURE-OFFER-SCOPE-COMPARABILITY', '16A0E00D02351E82359A5B76A4FD7C0656528E3F1F0D1CB1B945989B0A25810A', None),
    ('hotel_pickup','HOTEL-DAILY-PICKUP-MONITOR','DA1067AF6DFC56C04A606F479E0B5E38CD84102F64A94F3C49E45A6156760D5C',None),
    ('review_circuit','COMMUNICATION-REVISION-REVIEW-CIRCUIT','EFFC7B44EFA904F8C090C0A6EEE51AAD7323B44131626252A6E770FAF6874ECA',None),
    ('shrinkage','RETAIL-SHRINKAGE-ATTRIBUTION','A4580196C7531B5847D9055AFE3D6D040E575D76F602005A56559A34ADA7A160',None),
    ('operation_dependencies','MANUFACTURING-OPERATION-DEPENDENCY-AUDIT','AC50AFA21CC008C4291B28CC5D02595D8A345CDFEE06B2BDB14176D90B275A99',None),
    ('delay_dispersion','LOGISTICS-TRANSIT-DELAY-DISPERSION','2C4D05AC2F340A980A2E2247CDB4AB512E3727F9DD345CBE72A111F39782C43E',None),
    ('scenario_crossover','LOGISTICS-SCENARIO-COST-CROSSOVER','2A7408B73CB22DE32D137E6E3C4FF48F5EF033221907A5E7AE1AE12D7DD30772',None),
    ('imposition_geometry','PRINT-IMPOSITION-GEOMETRY-AUDIT','929BE72A7812BC31E3E140345DE02B0EDB4CC6B1DDA08AC8F5F088EFA889CDBF',None),
    ('season_coverage','TRAVEL-SEASON-COVERAGE-MAP','267C71FD113C6CB10B7325092E029A03E2BD7246A3148966005FDB4D23759F86',None),
    ('linen_demand','HOTEL-LINEN-DEMAND-CAPACITY','7AA0147652F3ADC9784350421B78E7901B47B68CB55CFE7F60FE494810889F2F',None),
    ('wholesale_packs', 'WHOLESALE-MINIMUM-PACK-FEASIBILITY', '9303CD4A6451ED0D7B6B0E47021E81CC7011EF6F3E5C903AC4C2B581806906BB', None),
    ('provider_concentration', 'LOGISTICS-PROVIDER-VOLUME-CONCENTRATION', 'F7C9D32B94D68884041A03F5880D5C0A241A85C076F971FAB7E13329F4483CB7', None),
    ('estimate_options', 'ESTIMATE-ACTIVATED-OPTION-SCENARIO', '8DA2CCEFCF7BC82797F66CC20F90AD594C88537EBC16461CF1DB913FD4FE9582', None),
    ('stock_transfers','LOGISTICS-ELIGIBLE-STOCK-TRANSFER-PLAN','2802B08EC42A4AB946C1C2B95F4F630C037AA665B5C7F655185BD540E0ECBAC7',None),
    ('forecast_bias','LOGISTICS-FORECAST-BIAS-ABSOLUTE-ERROR','AE1F8A67D1885605FFEDD8559CD6CE51E15BED0298EA59723D543B6EFF6E2E13',None),
    ('hotel_arrivals','HOTEL-ARRIVAL-WINDOW-WORKLOAD','96459B20F1B2045DF76B46E620FDFEF57E6AB1549238BD5D21F2ABA3DE0A1362',None),
    ('delivery_exact','DELIVERY-EXACT-TIME-WINDOW-ROUTE','43C65089664391192D98974DCE99CC7BFA5657CB766F74049DF0B211CCF2E798',None),
    ('cut_exact','WOOD-LINEAR-CUT-PLAN-EXACT','A688D0BCCE3F78BE525541B01F141720C3B616D84BFA088AAA01BC4AF0B52247',None),
    ('lot_cost_exact','LOGISTICS-EXACT-LOT-COST-PLAN','3FCEF4951C8A07483D576B83D57780C02ED32257FA08C2D80E08BB0B1012C014',None),
    ('workshop_exact','WORKSHOP-EXACT-WEIGHTED-TARDINESS','66FC633AF03B9C1D52EEA3223ADED15345558733A4A608DD4DA60355E844ACAA',None),
    ('rental_exact','RENTAL-EXACT-ASSET-ASSIGNMENT','4D50FD8B9F68848C94EC2C4155A2DE799FA7665C861F5A77A816B3F0F083BFF0',None),
    ('payment_subset_exact','ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET','ED7E65BFF3BB4F0ADA025E72C890CE6C1914FA92866B894109BCFB4C2883A99A',None),
    ('process_alignment_exact','QUALITY-EXACT-PROCESS-ALIGNMENT','D846A6F251780A699BFB4FA5313550CF1AB2094712BA1FCA44AB8AF191DDD834',None),
    ('print_strip_exact','PRINT-EXACT-STRIP-IMPOSITION','39599DF5C149615495BA7399C5DF8A8F512B1D79823E43AFD64FEC17800A8D41',None),
    ('support_sla_exact','SUPPORT-EXACT-BUSINESS-SLA','A39AEDE57024A25A6A5698B63D66AA1989468E5DB24D55C9CB40EC007A2EB037',None),
    ('shift_oee_exact','MANUFACTURING-EXACT-SHIFT-OEE','6F1C54BB71A4262166D0EEB3932C3DD516E576CC4C206584ED08F9E98DD8F4F9',None),
    ('event_room_exact','EVENT-EXACT-ROOM-POOL','F38F5A6B48FD8B7AB7062E9BFDA7410127BE50B8AD43D51CB3C8E1D5F00A0AC6',None),
    ('supplier_tiers_exact','PROCUREMENT-EXACT-SUPPLIER-TIERS','D31113F8FF53AB81F1346DD87802B8974585B40429B358FB9A7A311E56649EBD',None),
    ('energy_peak_exact','ENERGY-EXACT-ROLLING-PEAK','EE2D8AD5FC483F29C04ADC6F225B7ABE8B8D1FADCE7E6C173F9699C491A85EF9',None),
    ('pchart_exact','QUALITY-EXACT-PCHART-REVIEW','1AB4AB37103DA61C741C5068303E94CEC7EF15647842F46323BB27F5F2E60690',None),
    ('menu_purchase_exact','CATERING-EXACT-MENU-PURCHASE','0FBE6B526E03F181D3ABE3F35B07A357A1690C70E73FD6A4C11271160A1A231D',None),
    ('contact_queue_staff','CONTACT-CENTER-QUEUE-STAFFING','8506E6EAAB26E8041E8476E67E7F4A3368F6A53E1AEB83C394C1F0C24419932C',None),
    ('fleet_energy_exact','FLEET-EXACT-ENERGY-ALLOCATION','10C0381720D97107B762B8ABBAB4A3B7C3154CE537CAFD5DC2CAF0C78258D6FB',None),
    ('sparse_demand','SUPPLY-INTERMITTENT-DEMAND-BACKTEST','8D7BF35B72C73102F263E92ACDD154A791B2B9EECA63F4EF6974B56C2BB9D698',None),
    ('km_reliability','QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY','77B2412AFB255879A9560D593746DD3DA08E8E261A36E2600B70F7CA6146E30F',None),
    ('label_review','PROCUREMENT-EXACT-LABEL-REVIEW','69E789EBB7ACF41E7269BB0D4A36DFCC46C4BBEA57D3EA40840E208B84638288',None),
    ('attribute_agreement','QUALITY-EXACT-ATTRIBUTE-AGREEMENT','6A1A1AD573181EC1EE5C0945CDF48024FA574635BE077F69A3DD37E8FF2218B2',None),
    ('histogram','AUTONOMOUS-EXACT-GROUP-HISTOGRAM','801D7DFFBE279AB4D60F314892C933DB32A10933A01364480E4A8B16FDD52E9C',None),
    ('sequence_gap','AUTONOMOUS-EXACT-SEQUENCE-GAP','091E24D7787D23283DDC2045558049270F095858404AE9EE8A2170117D4EF299',None),
    ('terminology','AUTONOMOUS-EXACT-TERMINOLOGY','B05F96105DF26890395A8BE074D0FA98563632E6F1D152468A57E5D448B63FD2',None),
    ('capacity_assignment','AUTONOMOUS-EXACT-CAPACITY-ASSIGNMENT','79A8F46DEEDCE63268C2BF58335BDD989776F00926DB4BDD89F34D508734BE62',None),
    ('error_budget','AUTONOMOUS-EXACT-ERROR-BUDGET','07BAE861305FAE1BAA38AAE64DEC647A5928D5F3B05103A47AF37647F517E6D1',None),
    ('restore_evidence','AUTONOMOUS-EXACT-RESTORE-EVIDENCE','458134CD2CB47C67190C798B5CD3723AD98CF04D3297BE49975E2C1201BE47FD',None),
    ('ticket_classifier','AUTONOMOUS-EXACT-TICKET-CLASSIFIER','C3EA53DF0324AD4CFB41B2785D1E76C391A5F7E98FE8320537BE8F33BEBF3E40',None),
    ('price_grid','AUTONOMOUS-EXACT-PRICE-GRID','A240A620C4E0D2CDF89461346E121B944B73C65832A64DB82DF37061BAA90304',None),
    ('complaint_queue','AUTONOMOUS-EXACT-COMPLAINT-QUEUE','6B6E463DD82A1B0798E31548A40E63C5EB2EDE746984F1BEE2138E80B0FCE260',None),
    ('channel_contribution','AUTONOMOUS-EXACT-CHANNEL-CONTRIBUTION','F43A1A4C2ED74EA75CF446BBE77DA487F3DC77DB59DFB0B6F22B5055D1F33A22',None),
    ('rental_rotation','AUTONOMOUS-EXACT-RENTAL-ROTATION','EB311522A55897570A869475332F71A2FA3CDF3421170D1857DA69000877BF73',None),
    ('recipe_cost','AUTONOMOUS-EXACT-RECIPE-COST','6702F2B3FE451EDA57A61B1449E4FB02B494632A667A52FCFB20830B4878F17F',None),
)

HISTOGRAM_WORKFLOW='AUTONOMOUS-EXACT-GROUP-HISTOGRAM'
SEQUENCE_WORKFLOW='AUTONOMOUS-EXACT-SEQUENCE-GAP'
TERMINOLOGY_WORKFLOW='AUTONOMOUS-EXACT-TERMINOLOGY'
CAPACITY_ASSIGNMENT_WORKFLOW='AUTONOMOUS-EXACT-CAPACITY-ASSIGNMENT'
ERROR_BUDGET_WORKFLOW='AUTONOMOUS-EXACT-ERROR-BUDGET'
RESTORE_EVIDENCE_WORKFLOW='AUTONOMOUS-EXACT-RESTORE-EVIDENCE'
TICKET_CLASSIFIER_WORKFLOW='AUTONOMOUS-EXACT-TICKET-CLASSIFIER'
PRICE_GRID_WORKFLOW='AUTONOMOUS-EXACT-PRICE-GRID'
COMPLAINT_QUEUE_WORKFLOW='AUTONOMOUS-EXACT-COMPLAINT-QUEUE'
CHANNEL_CONTRIBUTION_WORKFLOW='AUTONOMOUS-EXACT-CHANNEL-CONTRIBUTION'
RENTAL_ROTATION_WORKFLOW='AUTONOMOUS-EXACT-RENTAL-ROTATION'
RECIPE_COST_WORKFLOW='AUTONOMOUS-EXACT-RECIPE-COST'
AUTONOMOUS_PROFILE_KINDS={RECIPE_COST_WORKFLOW:'recipe_cost',RENTAL_ROTATION_WORKFLOW:'rental_rotation',CHANNEL_CONTRIBUTION_WORKFLOW:'channel_contribution',COMPLAINT_QUEUE_WORKFLOW:'complaint_queue',PRICE_GRID_WORKFLOW:'price_grid',TICKET_CLASSIFIER_WORKFLOW:'ticket_classifier',RESTORE_EVIDENCE_WORKFLOW:'restore_evidence',ERROR_BUDGET_WORKFLOW:'error_budget',HISTOGRAM_WORKFLOW:'histogram',SEQUENCE_WORKFLOW:'sequence_gap',TERMINOLOGY_WORKFLOW:'terminology',CAPACITY_ASSIGNMENT_WORKFLOW:'capacity_assignment'}
def profile_definition(workflow):
    import build_utilities
    if workflow==HISTOGRAM_WORKFLOW:
        from titan_intelligence import compile_histogram
        return compile_histogram({'kind':'histogram'})
    if workflow==SEQUENCE_WORKFLOW:
        from titan_intelligence import compile_sequence_gap
        return compile_sequence_gap({'kind':'sequence_gap'})
    if workflow==TERMINOLOGY_WORKFLOW:
        from titan_intelligence import compile_terminology
        return compile_terminology({'kind':'terminology'})
    if workflow==RECIPE_COST_WORKFLOW:
        from titan_intelligence import compile_recipe_cost
        return compile_recipe_cost({"kind":"recipe_cost"})
    if workflow==RENTAL_ROTATION_WORKFLOW:
        from titan_intelligence import compile_rental_rotation
        return compile_rental_rotation({"kind":"rental_rotation"})
    if workflow==CHANNEL_CONTRIBUTION_WORKFLOW:
        from titan_intelligence import compile_channel_contribution
        return compile_channel_contribution({"kind":"channel_contribution"})
    if workflow==COMPLAINT_QUEUE_WORKFLOW:
        from titan_intelligence import compile_complaint_queue
        return compile_complaint_queue({'kind':'complaint_queue'})
    if workflow==PRICE_GRID_WORKFLOW:
        from titan_intelligence import compile_price_grid
        return compile_price_grid({'kind':'price_grid'})
    if workflow==TICKET_CLASSIFIER_WORKFLOW:
        from titan_intelligence import compile_ticket_classifier
        return compile_ticket_classifier({'kind':'ticket_classifier'})
    if workflow==RESTORE_EVIDENCE_WORKFLOW:
        from titan_intelligence import compile_restore_evidence
        return compile_restore_evidence({'kind':'restore_evidence'})
    if workflow==ERROR_BUDGET_WORKFLOW:
        from titan_intelligence import compile_error_budget
        return compile_error_budget({'kind':'error_budget'})
    if workflow==CAPACITY_ASSIGNMENT_WORKFLOW:
        from titan_intelligence import compile_capacity_assignment
        return compile_capacity_assignment({'kind':'capacity_assignment'})
    return build_utilities.CURATED_WORKFLOWS[workflow]

def profile_guide(workflow):
    import build_utilities
    if workflow==HISTOGRAM_WORKFLOW:
        from titan_intelligence import HISTOGRAM_GUIDE
        return HISTOGRAM_GUIDE
    if workflow==SEQUENCE_WORKFLOW:
        from titan_intelligence import SEQUENCE_GUIDE
        return SEQUENCE_GUIDE
    if workflow==TERMINOLOGY_WORKFLOW:
        from titan_intelligence import TERMINOLOGY_GUIDE
        return TERMINOLOGY_GUIDE
    if workflow==RECIPE_COST_WORKFLOW:
        from titan_intelligence import RECIPE_COST_GUIDE
        return RECIPE_COST_GUIDE
    if workflow==RENTAL_ROTATION_WORKFLOW:
        from titan_intelligence import RENTAL_ROTATION_GUIDE
        return RENTAL_ROTATION_GUIDE
    if workflow==CHANNEL_CONTRIBUTION_WORKFLOW:
        from titan_intelligence import CHANNEL_CONTRIBUTION_GUIDE
        return CHANNEL_CONTRIBUTION_GUIDE
    if workflow==COMPLAINT_QUEUE_WORKFLOW:
        from titan_intelligence import COMPLAINT_QUEUE_GUIDE
        return COMPLAINT_QUEUE_GUIDE
    if workflow==PRICE_GRID_WORKFLOW:
        from titan_intelligence import PRICE_GRID_GUIDE
        return PRICE_GRID_GUIDE
    if workflow==TICKET_CLASSIFIER_WORKFLOW:
        from titan_intelligence import TICKET_CLASSIFIER_GUIDE
        return TICKET_CLASSIFIER_GUIDE
    if workflow==RESTORE_EVIDENCE_WORKFLOW:
        from titan_intelligence import RESTORE_EVIDENCE_GUIDE
        return RESTORE_EVIDENCE_GUIDE
    if workflow==ERROR_BUDGET_WORKFLOW:
        from titan_intelligence import ERROR_BUDGET_GUIDE
        return ERROR_BUDGET_GUIDE
    if workflow==CAPACITY_ASSIGNMENT_WORKFLOW:
        from titan_intelligence import CAPACITY_ASSIGNMENT_GUIDE
        return CAPACITY_ASSIGNMENT_GUIDE
    return build_utilities.PROFESSION_WORKFLOW_GUIDES[workflow]

def independent_workload(profile,scale=1):
    """Independent oracle; fourfold workload is a bounded stress option."""
    if type(scale) is not int or scale not in (1,4):raise ValueError("unsupported workload scale")
    from fractions import Fraction
    from datetime import date,timedelta
    from statistics import median_low
    from math import ceil
    inputs=[];outputs=[]
    review=date(2026,12,24)
    if profile=='recipe_cost':
        from math import lcm,gcd
        for i in range(1000*scale):
            recipe=f'R{i:05}';cur=('EUR','USD','JPY')[i%3];portions=1+i%19;target=100+i%37
            inputs.append([recipe+'H',recipe,cur,'recipe','','','','','','',portions,target])
            terms=[];missing=0
            for j in range(4):
                qty=100+(i+j)%101;y=7500+(i+j)%2501;price=0 if j==0 else 300+(i+j)%500
                unknown=j==1 and i%13==0;missing+=unknown
                inputs.append([recipe+str(j),recipe,cur,'ingredient',f'I{j}','g',qty,y,'' if unknown else price,1000,'',''])
                terms.append((qty*10000*price,y*1000*portions))
            if missing:outputs.append([recipe,cur,4,missing,'','','','','','','','incomplete_review']);continue
            den=lcm(*(b for _,b in terms));n=sum(a*(den//b) for a,b in terms);g=gcd(n,den);n//=g;den//=g;dn=n-target*den;g=gcd(dn,den)
            outputs.append([recipe,cur,4,0,portions,target,n,den,n//den+int(2*(n%den)>=den),dn//g,den//g,'over_target' if dn>0 else 'at_target' if dn==0 else 'within_target'])
        return list(reversed(inputs)),outputs
    if profile=='rental_rotation':
        from fractions import Fraction
        for i in range(1000*scale):
            rot=f'R{i:05}';cur=('EUR','USD','JPY')[i%3]
            cap=1000+i%31;tr=200+i%17;re=300+i%19;mins=i%91;rate=500+i%23
            missing=i%11==0
            inputs.extend([[rot+'A',rot,cur,'transport' if missing else 'budget',100 if missing else cap,'',''],[rot+'B',rot,cur,'transport',tr,'',''],[rot+'C',rot,cur,'refurbishment',re,'',''],[rot+'D',rot,cur,'labor','',mins,rate],[rot+'E',rot,cur,'labor','',1,30]])
            labor=Fraction(mins*rate+30,60);total=tr+re+labor
            if missing:outputs.append([rot,cur,'',tr+100,re,int(labor*60),'','','','incomplete_review','budget'])
            else:outputs.append([rot,cur,cap,tr,re,int(labor*60),int(total*60),int(total+Fraction(1,2)),int((total-cap)*60),'over_cap' if total>cap else 'at_cap' if total==cap else 'within_cap',''])
        return list(reversed(inputs)),outputs
    if profile=='channel_contribution':
        # Distinct signed transactions spread over 12 channel/currency pairs;
        # incomplete groups deliberately include missing costs or fees.
        for i in range(5000*scale):
            channel=f'C{i%4}';currency=('EUR','USD','JPY')[(i//4)%3]
            net=(1000+i%51)*(-1 if i%7==0 else 1)
            cost='' if i%11==0 and channel=='C0' else str((300+i%31)*(-1 if i%7==0 else 1))
            fee='' if i%13==0 and channel=='C1' else str(50*(-1 if i%7==0 else 1))
            inputs.append([f'R{i:05}',channel,currency,str(net),cost,fee])
        for channel,currency in sorted({(x[1],x[2]) for x in inputs}):
            group=[x for x in inputs if (x[1],x[2])==(channel,currency)]
            net=sum(int(x[3]) for x in group);cost=sum(int(x[4]) for x in group if x[4]);fee=sum(int(x[5]) for x in group if x[5])
            missing_cost=sum(not x[4] for x in group);missing_fee=sum(not x[5] for x in group)
            complete=not(missing_cost or missing_fee)
            outputs.append([channel,currency,len(group),net,cost,fee,missing_cost,missing_fee,net-cost-fee if complete else '', 'complete' if complete else 'incomplete_review'])
        return inputs,outputs
    if profile=='complaint_queue':
        inputs.extend([['snapshot','','','','','100',''],['policy','','billing','finance','','20',''],['policy','','shipping','operations','','10',''],['policy','','returns','finance','','30','']])
        groups={'finance':[],'operations':[]};unknown=[]
        for i in range(5000*scale-4):
            key=f'T{i:05}';opened=i%101;age=100-opened;cat=('billing','shipping','returns','unknown')[i%4]
            inputs.append(['ticket',key,cat,'',str(opened),'','open'])
            if cat=='unknown':unknown.append(['ticket','',key,cat,age,'','','','unknown_category_review','','']);continue
            queue,duration=('finance',20) if cat=='billing' else ('operations',10) if cat=='shipping' else ('finance',30)
            due=opened+duration;remain=due-100
            groups[queue].append((due,opened,key,cat,age,remain))
        for queue,items in sorted(groups.items()):
            for rank,(due,opened,key,cat,age,remain) in enumerate(sorted(items),1):
                outputs.append(['ticket',queue,key,cat,age,due,remain,rank,'overdue' if remain<0 else 'at_limit' if remain==0 else 'within_target','',''])
            outputs.append(['summary',queue,'','','','','','','open_queue',len(items),sum(x[-1]<0 for x in items)])
        outputs.extend(unknown)
        outputs.append(['summary','','','','','','','','unmapped_open',len(unknown),''])
        return inputs,outputs
    if profile=='price_grid':
        for i in range(2500*scale):
            line=f'Q{i:05d}';old=i%10000;new=old+1
            currency='EUR' if i%4 else 'USD'
            inputs.extend([['old','V1',line,'EUR','piece','STD','1',str(old)],['new','V2',line,currency,'piece','STD','1',str(new)]])
            outputs.append([line,'V1','V2',1,1,old,new,1 if currency=='EUR' else '', 'increased' if currency=='EUR' else 'not_comparable','' if currency=='EUR' else 'currency'])
        return inputs,outputs
    if profile=='ticket_classifier':
        inputs.extend([list(x) for x in [('train', 'A1', 'affichage', 'écran image panneau'), ('train', 'A2', 'affichage', 'écran couleur image'), ('train', 'D1', 'documentation', 'document manuel notice'), ('train', 'D2', 'documentation', 'manuel version document'), ('train', 'S1', 'stocks', 'stock rayon quantité'), ('train', 'S2', 'stocks', 'stock livraison rayon'), ('test', 'T1', 'affichage', 'écran panneau couleur'), ('test', 'T2', 'stocks', 'stock quantité livraison'), ('test', 'T3', 'documentation', 'manuel notice version'), ('predict', 'P1', '', 'stock stock livraison'), ('predict', 'P2', '', 'monde inconnu'), ('predict', 'P3', '', 'écran stock'), ('predict', 'P4', '', 'notice')]]);outputs.extend([list(x) for x in [('predict', 'P1', '', 'stocks', 3, 3, 'suggestion', '', '', '', ''), ('predict', 'P2', '', '', 0, 2, 'insufficient_known_words', '', '', '', ''), ('predict', 'P3', '', '', 2, 2, 'ambiguous_review', '', '', '', ''), ('predict', 'P4', '', '', 1, 1, 'insufficient_known_words', '', '', '', ''), ('test', 'T1', 'affichage', 'affichage', 3, 3, 'suggestion', '', '', '', ''), ('test', 'T2', 'stocks', 'stocks', 3, 3, 'suggestion', '', '', '', ''), ('test', 'T3', 'documentation', 'documentation', 3, 3, 'suggestion', '', '', '', '')]])
        for i in range(5000*scale-len(inputs)):
            k=f'Q{i:05d}';label='stocks' if i%2 else 'affichage';inputs.append(['predict',k,'','stock quantité livraison' if i%2 else 'écran panneau couleur'])
            outputs.append(['predict',k,'',label,3,3,'suggestion','','','',''])
        # Sort the explicitly known synthetic classifications by unique ticket ID.
        outputs.sort(key=lambda row:row[1]);outputs.append(['evaluation','','','','','','heldout_only',3,3,3,1])
        return inputs,outputs
    if profile=='restore_evidence':
        for i in range(250*scale):
            k=f'B{i:04d}';inputs.extend([['backup',k,'S',10,'','']]+[['report',k,'S',11+j,f'R{i:04d}-{j:02d}','positive' if j<18 else 'negative'] for j in range(19)])
            outputs.append(['backup',k,'S','',29,19,18,28,'latest_declared_negative'])
        return inputs,outputs
    if profile=='error_budget':
        for i in range(250*scale):
            k=f'Q{i:04}';inputs.extend([['window',k,0,1000,990000]]+[['observed',k,j*100,(j+1)*100,''] for j in range(10)]+[['failure',k,j*100+10,j*100+12,''] for j in range(9)])
            outputs.append([k,1000,1000,18,0,10,1,-8,1,-8,1,9,5,'breached'])
        return inputs,outputs
    if profile=='capacity_assignment':
        for i in range(250*scale):
            plan=f'Q{i:04}';pools=['A','B','C','D'];pairs=[('fr','en'),('fr','de'),('fr','it'),('fr','es')];local=[]
            for j,(pool,(src,dst)) in enumerate(zip(pools,pairs)):
                inputs.append([plan,'pool',pool,'','','','',7])
                for k,role in enumerate(('review','translation')):
                    lot=f'L{2*j+k}';units=3+k;inputs.append([plan,'eligible',pool,'',src,dst,role,'']);inputs.append([plan,'lot','',lot,src,dst,role,units]);local.append([plan,'lot',lot,pool,units,'','proposed_whole_lot'])
            outputs.extend(local+[[plan,'pool','',pool,7,0,'capacity_remaining'] for pool in pools]+[[plan,'summary','','',28,0,'all_lots_covered']])
        return inputs,outputs
    if profile=='terminology':
        n=1000*scale
        inputs=[['term',f'T{i:04d}','fr','en',f'mot{i:04d}',f'word{i:04d}'] for i in range(n)]
        inputs.extend(['segment',f'S{i:05d}','fr','en',f'mot{i%n:04d}',f'word{i%n:04d}' if i%2 else 'absent'] for i in range(4*n))
        outputs=[(f'S{i:05d}',f'T{i%n:04d}',1,i%2,'present' if i%2 else 'missing_target') for i in range(4*n)]
        return inputs,outputs
    if profile=='sequence_gap':
        from itertools import groupby
        for g in range(100*scale):
            group=f'G{g:04d}';lo=g*100;hi=lo+49
            missing={3,4,17,30,31,32}
            values=[lo+i for i in range(50) if i not in missing]+[lo+5,lo+22,lo+22,hi+1,hi+1]
            inputs.append(['range',group,'',lo,hi]);inputs.extend(['observed',group,v,'',''] for v in reversed(values))
            # Enumerate the finite declared range independently from the production interval sweep.
            absent=[v for v in range(lo,hi+1) if v not in values]
            for _,run in groupby(enumerate(absent),lambda pair:pair[1]-pair[0]):
                span=[v for _,v in run];outputs.append([group,'absent_expected_indices',span[0],span[-1],len(span)])
            for v in sorted(set(values)):
                count=values.count(v)
                if count>1:outputs.append([group,'duplicate_index',v,v,count-1])
                if not lo<=v<=hi:outputs.append([group,'outside_expected_range',v,v,count])
        return inputs,sorted(outputs)
    if profile=='histogram':
        for g in range(100*scale):
            group=f'G{g:04d}';bounds=[0,5+g%9,19,40,55+g%11]
            # Boundary observations, zeros, overflow and uneven frequencies;
            # independent direct predicates rather than bisect.
            values=[0,*bounds,10**12]+[((i*17+g*3)%87) for i in range(38)]
            inputs.extend(['bound',group,'',b] for b in bounds)
            inputs.extend(['observation',group,f'R{i:02d}',v] for i,v in enumerate(values))
            previous=0
            for i,b in enumerate(bounds):
                cumulative=sum(v<=b for v in values)
                outputs.append([group,bounds[i-1] if i else '',b,cumulative-previous,cumulative])
                previous=cumulative
            outputs.append([group,bounds[-1],'',len(values)-previous,len(values)])
        return list(reversed(inputs)),outputs
    if profile=='attribute_agreement':
        from decimal import Decimal,localcontext,ROUND_HALF_UP
        pairs=[('A','A'),('B','B'),('C','C'),('A','B'),('B','C'),('C','A')]
        for g in range(200*scale):
            batch=f'B{g:04d}';obs=[pairs[(j+g)%len(pairs)] for j in range(25)]
            inputs.extend([batch,f'S{j:02d}',a,b] for j,(a,b) in enumerate(obs));labels=sorted({x for p in obs for x in p})
            for a in labels:
                for b in labels:
                    n=obs.count((a,b))
                    if n:outputs.append([batch,'cell',a,b,n,'','','','','','agreement_cell' if a==b else 'disagreement_cell'])
            n=len(obs);observed=Fraction(sum(a==b for a,b in obs),n)
            expected=Fraction(sum(x[0]==y[1] for x in obs for y in obs),n*n)
            def rnd(f):
                with localcontext() as ctx:
                    ctx.prec=60
                    return int((Decimal(f.numerator)*1000000/Decimal(f.denominator)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            outputs.append([batch,'summary','','',n,int(observed*n),n-int(observed*n),rnd(observed),rnd(expected),rnd((observed-expected)/(1-expected)),'descriptive_agreement'])
        return list(reversed(inputs)),outputs
    if profile=='label_review':
        from unicodedata import normalize,category
        def tokenize(text):
            normalized=normalize('NFKD',text.casefold());words=[];current=''
            for char in normalized:
                if category(char).startswith('M'):continue
                if char.isalnum():current+=char
                elif current:words.append(current);current=''
            if current:words.append(current)
            return set(words)
        references=['Vis acier inox','Vis acier zingué','Vis acier inox','Boulon noir M10','Écrou laiton']
        queries=[('Acier inox vis',5000),('Vis acier zingué',5000),('Écrou laiton',10000),('Boulon noir M12',5000),('Joint cuivre',1000)]
        def rnd(f):
            q,r=divmod(10000*f.numerator,f.denominator);return q+int(2*r>=f.denominator)
        for i in range(500*scale):
            g=f'F{i:05d}'
            inputs.extend(['reference',g,f'R{j}',label,''] for j,label in enumerate(references))
            for j,(label,threshold) in enumerate(queries):
                inputs.append(['query',g,f'Q{j}',label,threshold]);wanted=tokenize(label)
                ranked=sorted([(Fraction(len(wanted&tokenize(ref)),len(wanted|tokenize(ref))),f'R{k}') for k,ref in enumerate(references)],reverse=True)
                accepted=[(score,rid) for score,rid in ranked if score>=Fraction(threshold,10000)]
                if not accepted:outputs.append([g,f'Q{j}','','','',0,0,'no_match_above_threshold']);continue
                best=accepted[0][0];ties=sum(score==best for score,_ in accepted)
                outputs.append([g,f'Q{j}',accepted[0][1] if ties==1 else '',rnd(best),rnd(accepted[1][0]) if len(accepted)>1 else '',len(accepted),ties,'unique_review_candidate' if ties==1 else 'ambiguous_review_required'])
        return list(reversed(inputs)),outputs
    if profile=='km_reliability':
        from fractions import Fraction
        from decimal import Decimal,localcontext,ROUND_HALF_UP
        from math import prod

        def km_oracle(cohort,obs,horizon):
            n=len(obs);times=sorted({t for t,_ in obs});curve=[]
            def rnd(f,scale):
                q,r=divmod(f.numerator*scale,f.denominator);return q+int(2*r>=f.denominator)
            def direct(t):
                factors=[];terms=[];fail_count=0
                for x in times:
                    if x>t:break
                    d=sum(1 for tt,ev in obs if tt==x and ev=='failure');risk=sum(tt>=x for tt,_ in obs)
                    if d:
                        factors.append(Fraction(risk-d,risk));fail_count+=d
                        if d<risk:terms.append(Fraction(d,risk*(risk-d)))
                s=prod(factors,start=Fraction(1));se=''
                if fail_count and 0<s<1:
                    v=s*s*sum(terms)
                    with localcontext() as ctx:
                        ctx.prec=80;se=int((Decimal(v.numerator)/Decimal(v.denominator)).sqrt().__mul__(Decimal(1000000)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
                return s,se
            for t in times:
                d=sum(tt==t and ev=='failure' for tt,ev in obs);c=sum(tt==t and ev=='right_censored' for tt,ev in obs);risk=sum(tt>=t for tt,_ in obs);survival,se=direct(t)
                curve.append([cohort,'curve',t,n,risk,d,c,rnd(survival,1000000),se,'','','','','failure_observed' if d else 'right_censor_only'])
            q=[next((t for t in times if direct(t)[0]<=threshold),'') for threshold in (Fraction(3,4),Fraction(1,2),Fraction(1,4))];f=sum(e=='failure' for _,e in obs);c=n-f
            if horizon>times[-1]:hvalues=['','',''];code='horizon_beyond_followup'
            else:
                boundaries=sorted({0,horizon,*[t for t in times if 0<t<horizon]});integral=sum((b-a)*direct(a)[0] for a,b in zip(boundaries,boundaries[1:]));s,se=direct(horizon);hvalues=[rnd(s,1000000),se,rnd(integral,1000)]
                code='no_observed_failures' if not f else 'median_not_reached' if q[1]=='' else 'observational_estimate'
            return curve+[[cohort,'summary',horizon,n,'',f,c,*hvalues,*q,code]]
        cases=[[(t,'failure' if (i+t)%3==0 else 'right_censored') for t in (2,4,5,7,10) for i in range(5)],[(t,'right_censored') for t in range(1,6) for i in range(5)],[(10,'right_censored')]*25,[(0 if i<5 else 3 if i<15 else 8,'failure') for i in range(25)]]
        expected=[km_oracle('X',obs,6) for obs in cases]
        for i in range(200*scale):
            key=f'C{i:05d}';j=i%len(cases)
            inputs.extend([[key,f'U{u:04d}',t,e,6] for u,(t,e) in enumerate(cases[j])])
            outputs.extend([[key,*row[1:]] for row in expected[j]])
        return list(reversed(inputs)),outputs
    if profile=='sparse_demand':
    
        def oracle_forecast(history):
            n=len(history)
            if n==0:return [0,0,0]
            events=[(i,x) for i,x in enumerate(history,1) if x]
            def rnd(v):
                q,r=divmod(v.numerator,v.denominator);return q+int(2*r>=v.denominator)
            avg=rnd(Fraction(1000*sum(history),n))
            if not events:return [avg,0,0]
            d=Fraction(4,5);a=Fraction(1,5);m=len(events);first=events[0][0]
            size=events[0][1]*d**(m-1)+sum(a*value*d**(m-1-j) for j,(_,value) in enumerate(events[1:],1))
            interval=first*d**(m-1)+sum(a*(events[j][0]-events[j-1][0])*d**(m-1-j) for j in range(1,m))
            prob=Fraction(1,first)*d**(n-first)+sum(a*d**(n-t) for t,_ in events[1:])
            return [avg,rnd(900*size/interval),rnd(1000*size*prob)]
    
        def oracle_item(key,history):
            n=len(history);idx=[t for t,x in enumerate(history,1) if x];run=n-(idx[-1] if idx else 0);k=max(8,(n+3)//4);train=n-k;end=oracle_forecast(history);prefix=[key,n,len(idx),run]
            if n<24 or sum(t<=train for t in idx)<2:return prefix+['','','']+end+['']*8+['insufficient_training_history']
            bias=[0]*3;errors=[0]*3
            for end_t in range(train,n):
                guesses=oracle_forecast(history[:end_t]);actual=1000*history[end_t]
                for j,g in enumerate(guesses):errors[j]+=abs(g-actual);bias[j]+=g-actual
            actual=sum(history[train:]);stats=prefix+[train,k,actual]+end+errors+bias
            if actual==0:return stats+['','','zero_only_holdout']
            order=sorted(range(3),key=lambda j:(errors[j],abs(bias[j]),j));selected=order[0];tie=(errors[order[0]],abs(bias[order[0]]))==(errors[order[1]],abs(bias[order[1]]))
            return stats+[('expanding_mean','croston_sba','tsb')[selected],end[selected],'backtest_tie' if tie else 'backtest_compared']
        histories=[[5 if t%4==0 else 0 for t in range(1,26)],[0]*25,[3,0,3]+[0]*22,[4]*25,[0]*17+[10,0,0,5,0,0,0,0],[2 if t%3==0 else 7 if t%5==0 else 0 for t in range(1,26)]]
        expected=[oracle_item('X',h) for h in histories]
        for i in range(200*scale):
            key=f'I{i:05d}';j=i%len(histories)
            inputs.extend([[key,t,x] for t,x in enumerate(histories[j],1)])
            outputs.append([key,*expected[j][1:]])
        return list(reversed(inputs)),outputs
    if profile=='fleet_energy_exact':
        import itertools
        cases=[([(3,200),(3,100),(2,300)],[(0,2,3,3),(1,2,2,2)]),
               ([(2,-100),(1,20),(0,15)],[(0,1,2,2),(1,3,3,3)]),
               ([(5,-10),(3,0),(2,20)],[(0,3,0,2),(0,2,0,1)]),
               ([(2,1),(3,3),(1,5)],[(0,3,3,3),(0,1,2,2)])]
        result=[]
        for slots,vehicles in cases:
            choices=[]
            for start,end,need,limit in vehicles:
                choices.append([a for a in itertools.product(*(range(min(limit,need,cap)+1) if start<=j<end else range(1) for j,(cap,price) in enumerate(slots))) if sum(a)<=need])
            best=None;allocations=[]
            for per in itertools.product(*choices):
                totals=list(map(sum,zip(*per)))
                if any(n>slot[0] for n,slot in zip(totals,slots)):continue
                objective=(-sum(totals),sum(n*slot[1] for n,slot in zip(totals,slots)))
                if best is None or objective<best:best=objective;allocations=[per]
                elif objective==best:allocations.append(per)
            if len(allocations)!=1:raise ValueError('nonunique oracle fixture')
            a=allocations[0];total=list(map(sum,zip(*a)));expected=[]
            for i,parts in enumerate(a):
                for j,amount in enumerate(parts):
                    if amount:expected.append(['allocation',f'V{i}',f'S{j}',amount,'','',amount*slots[j][1],'allocated'])
            for i,parts in enumerate(a):
                used=sum(parts);need=vehicles[i][2];cost=sum(n*slots[j][1] for j,n in enumerate(parts));expected.append(['vehicle',f'V{i}','',used,need,need-used,cost,'need_met' if used==need else 'need_unmet'])
            for j,(cap,price) in enumerate(slots):expected.append(['slot','',f'S{j}',total[j],cap,cap-total[j],total[j]*price,'capacity_ok'])
            demand=sum(v[2] for v in vehicles);sent=sum(total);expected.append(['plan','','',sent,demand,demand-sent,best[1],'all_needs_met' if sent==demand else 'insufficient_capacity'])
            result.append((slots,vehicles,expected))
        inputs=[];outputs=[]
        for i in range(250*scale):
            plan=f'P{i:05d}';slots,vehicles,expected=result[i%len(result)]
            for j,(cap,price) in enumerate(slots):inputs.append(['slot',plan,f'S{j}',j,cap,'credit' if price<0 else 'charge',abs(price),'','','',''])
            for j,v in enumerate(vehicles):inputs.append(['vehicle',plan,f'V{j}','','','','',*v])
            outputs.extend([[plan,*r] for r in expected])
        return list(reversed(inputs)),outputs
    if profile=='contact_queue_staff':
        from decimal import Decimal,localcontext
        # Independent direct stationary-weight sum, using 50-digit Decimal
        # arithmetic on each bounded analytic scenario; no Erlang B recurrence.
        cases=[(10,600,60,0,6000,9000,2000,10),(1,600,300,0,5000,9000,0,10),
               (100,600,60,20,8000,9000,0,5),(0,600,60,20,8000,9000,0,5),
               (20,600,60,10,7500,5000,1000,30),(250,1800,120,20,8000,8500,2200,80),
               (2,1800,180,60,9000,9500,0,15)]
        expected=[]
        with localcontext() as ctx:
            ctx.prec=50
            for calls,duration,handle,seconds,target,occ,shrink,cap in cases:
                A=Decimal(calls*handle)/duration
                load=(calls*handle*1000+duration//2)//duration
                if not calls:
                    expected.append([0,0,0,0,10000,0,0,'no_forecast_calls'])
                    continue
                from math import factorial
                result=[load,'','','','','','','cap_insufficient']
                for n in range(1,cap+1):
                    if calls*handle*10000>duration*n*occ:continue
                    rho=A/n
                    tail=A**n/Decimal(factorial(n))/(1-rho)
                    delay=tail/(sum(A**k/Decimal(factorial(k)) for k in range(n))+tail)
                    service=1-delay*(-(Decimal(n)-A)*seconds/handle).exp()
                    gap=service-Decimal(target)/10000
                    if abs(gap)<=Decimal('1e-10'):
                        result[-1]='boundary_review';break
                    if gap>0:
                        planned=(n*10000+9999-shrink)//(10000-shrink)
                        result=[load,n,planned,round(delay*10000),round(service*10000),round(rho*10000),round(delay*handle/(n-A)*1000),'modeled_target_met'];break
                expected.append(result)
        for i in range(5000*scale):
            key=f'I{i:05d}';j=i%len(cases)
            inputs.append([key,*cases[j]]);outputs.append([key,*expected[j]])
        return list(reversed(inputs)),outputs
    if profile=='menu_purchase_exact':
        cases=[
            ((10,15,300,7500),(4,2,200,10000),(100,250,300),[550,1,700,1,100,3,750,900,150,1,'purchase_required']),
            ((10,0,300,7500),(4,4,200,5000),(500,250,300),[200,1,400,1,500,0,0,0,100,1,'stock_sufficient']),
            ((3,1,1,7500),(3,2,1,10000),(0,1,4),[1,1,10,9,0,2,2,8,8,9,'purchase_required']),
            ((1,1,5,10000),(1,1,5,10000),(10,5,0),[10,1,10,1,10,0,0,0,0,1,'stock_sufficient']),
        ]
        for i in range(1000*scale):
            key=f'P{i:05d}';a,b,supply,expected=cases[i%len(cases)]
            for j,(base,target,qty,yield_bp) in enumerate((a,b)):
                recipe=f'R{j}';inputs.append(['recipe',key,recipe,'','',base,target,'','','','',''])
                inputs.append(['ingredient',key,recipe,'I','g','','',qty,yield_bp,'','',''])
            inputs.append(['supply',key,'','I','g','','','','',*supply]);outputs.append([key,'I','g',2,*expected])
        return list(reversed(inputs)),outputs
    if profile=='pchart_exact':
        # 20 baseline + 5 subsequent samples. Baselines deliberately include
        # valid, degenerate, flagged and low-expected families.
        monitors=[(100,20),(100,1),(100,0),(20,2),(400,40)]
        for i in range(200*scale):
            key=f'P{i:04d}';kind=i%4
            base=[10]*20 if kind in (0,2) else [0]*20 if kind==1 else [0,20]+[10]*18
            sizes=[100]*20
            if kind==2:base=[1]*20
            D=sum(base);N=sum(sizes)
            for j,(n,d) in enumerate(zip(sizes,base)):inputs.append(['baseline',key,f'B{j:02d}',n,d])
            for j,(n,d) in enumerate(monitors):
                sample=f'M{j}';inputs.append(['monitor',key,sample,n,d])
                if kind:more=['','','','',('baseline_degenerate','baseline_small_expected','baseline_review')[kind-1]]
                else:more=([0,20,100,9,'above_upper'],[0,20,9,1,'no_single_point_signal'],[0,20,100,9,'below_lower'],['','','','','monitor_small_expected'],[21,59,0,1,'no_single_point_signal'])[j]
                outputs.append([key,sample,n,d,20,N,D,*more])
        return list(reversed(inputs)),outputs
    if profile=='energy_peak_exact':
        cases=[
            (15,2000,[(0,10,100),(10,20,500),(20,30,100)],[700,30,5,20,2200,1,2200,'above_threshold']),
            (15,2241,[(0,7,100),(7,20,500),(20,30,301)],[901,30,7,22,11204,5,2240,'below_threshold']),
            (15,2000,[(0,10,100),(11,20,500),(20,30,100)],[700,29,'','','','','','gap_review']),
            (40,500,[(0,10,100),(10,20,100),(20,30,100)],[300,30,'','','','','','insufficient_coverage']),
            (15,600,[(0,10,100),(10,20,100),(20,30,100)],[300,30,0,15,600,1,600,'at_threshold']),
            (15,1,[(0,10,0),(10,20,0),(20,30,0)],[0,30,0,15,0,1,0,'below_threshold']),
        ]
        for i in range(1250*scale):
            key=f'M{i:05d}';width,threshold,data,expected=cases[i%len(cases)]
            inputs.append(['config',key,'','','',width,threshold])
            inputs.extend([['reading',key,a,b,e,'',''] for a,b,e in data])
            outputs.append([key,width,threshold,*expected])
        return list(reversed(inputs)),outputs
    if profile=='supplier_tiers_exact':
        # Independently calculated all-units tiers: excess may be cheapest,
        # exact demand may split, or odd demand may be impossible.
        cases=[(8,2,1,10,0,610),(6,0,1,0,6,450),(7,0,1,2,5,585),(9,0,2,None,None,None)]
        for i in range(256*scale):
            key=f'R{i:04d}';demand,excess,pack,buy_a,buy_b,total=cases[i%4]
            inputs.extend([['request',key,'',demand,excess,'EUR','','','','','',''],
                           ['supplier',key,'A','','','',2,2,10,10,'',''],
                           ['supplier',key,'B','','','',pack,1,6,0,'',''],
                           ['tier',key,'A','','','','','','','',1,100],
                           ['tier',key,'A','','','','','','','',10,60],
                           ['tier',key,'B','','','','','','','',1,75]])
            if total is None:outputs.append([key,'',demand,'','','','','','','','EUR','no_feasible_plan']);continue
            for supplier,q,price,fee in [('A',buy_a,60 if buy_a==10 else 100,10),('B',buy_b,75,0)]:
                outputs.append([key,supplier,demand,q,price if q else 0,fee if q else 0,q*price+fee if q else 0,'','','','EUR','selected' if q else 'not_selected'])
            outputs.append([key,'',demand,'','','','',buy_a+buy_b,buy_a+buy_b-demand,total,'EUR','optimal_total'])
        return list(reversed(inputs)),outputs
    if profile=='event_room_exact':
        # Four independently determined buffered intervals per pool. Mix
        # exact touching, shared start, nested and disjoint intervals.
        cases=[
            ([(10,20,0,5),(20,30,0,0),(25,40,0,0),(40,50,0,0)],[1,2,1,1],2,20),
            ([(10,20,0,0),(10,20,0,0),(10,20,0,0),(20,30,0,0)],[1,2,3,1],3,10),
            ([(10,20,2,2),(22,30,0,0),(31,40,1,0),(41,50,1,0)],[1,1,1,1],1,8),
            ([(10,50,0,0),(15,20,0,0),(20,30,0,0),(25,40,0,0)],[1,2,2,3],3,25),
        ]
        for i in range(1000*scale):
            pool=f'P{i:05d}';cap=i%4;times,rooms,peak,at=cases[i%4]
            inputs.append(['pool',pool,'','','','','',cap])
            for j,((a,b,setup,reset),room) in enumerate(zip(times,rooms)):
                key=f'B{j}';inputs.append(['booking',pool,key,a,b,setup,reset,''])
                outputs.append([pool,key,a,b,a-setup,b+reset,room,cap,'','','','assigned' if room<=cap else 'additional_room_required'])
            outputs.append([pool,'','','','','','',cap,peak,max(peak-cap,0),at,'pool_total'])
        return list(reversed(inputs)),outputs
    if profile=='shift_oee_exact':
        # Independently calculated loss breakdowns, including undefined ratios
        # and impossible cycle times, on four records per independent shift.
        normal=(('excluded',10,20),('stop',15,30),('stop',25,40))
        excluded=(('excluded',0,100),('stop',15,30),('stop',25,40))
        stopped=(('excluded',10,20),('stop',0,100),('stop',0,5))
        overlap=(('excluded',10,20),('excluded',15,25),('stop',20,40))
        cases=[
            (60,54,normal,[10,90000,20000,70000,60,54,7777,8571,9000,6000,10000,6000,54000,'ok']),
            (71,70,normal,[10,90000,20000,70000,71,70,7777,'','','','','','','review_ideal_cycle']),
            (0,0,excluded,[100,0,0,0,0,0,'','','','',0,0,0,'no_planned_time']),
            (0,0,stopped,[10,90000,90000,0,0,0,0,'','',0,0,0,0,'no_run_time']),
            (0,0,normal,[10,90000,20000,70000,0,0,7777,0,'',0,70000,0,0,'no_parts']),
            (50,40,overlap,[15,85000,15000,70000,50,40,8235,7142,8000,4705,20000,10000,40000,'ok']),
            (1,1,excluded,[100,0,0,0,1,1,'','','','','','','','review_no_planned_time']),
            (1,1,stopped,[10,90000,90000,0,1,1,0,'','','','','','','review_no_run_time']),
        ]
        for i in range(1250*scale):
            key=f'S{i:05d}';total,good,events,expected=cases[i%len(cases)]
            inputs.append(['shift',key,0,100,1000,total,good])
            inputs.extend([[kind,key,a,b,'','',''] for kind,a,b in events])
            outputs.append([key,100,*expected])
        return list(reversed(inputs)),outputs
    if profile=='support_sla_exact':
        # Thu 15:00 to Mon 11:00, Friday closed, weekend closed.
        # Gross 4h; overlapping pauses Thu 15:30..17:30 intersect
        # only 90 work minutes. Net exactly 150 across statuses.
        for wd in range(5):inputs.append(['window','',wd,'09:00','17:00','','','','',''])
        inputs.append(['closure','','','','','2026-12-25','','','',''])
        for i in range(250*scale):
            key=f'T{i:04d}';target=(150,180,120,150,120)[i%5];status='closed' if i%5>=3 else 'open'
            inputs.append(['ticket',key,'','','','','2026-12-24T15:00','2026-12-28T11:00',target,status])
            inputs.append(['pause',key,'','','','','2026-12-24T15:30','2026-12-24T16:30','',''])
            inputs.append(['pause',key,'','','','','2026-12-24T16:00','2026-12-24T17:30','',''])
            # Extra overlapping pauses add no business time and balance
            # the six shared calendar rows onto the exact 4x input size.
            if scale==4 and i<18:inputs.append(['pause',key,'','','','','2026-12-24T16:15','2026-12-24T16:45','',''])
            label=('open_at_limit','open_remaining','open_breached','closed_within','closed_breached')[i%5]
            outputs.append([key,5520,240,90,150,target,max(0,target-150),max(0,150-target),label])
        return list(reversed(inputs)),outputs
    if profile=='print_strip_exact':
        # Five analytically constructed layouts. A 1000x700 sheet fits
        # two 400x300 plus three rotated 300x400 in two bands.
        # Gutters forbid that combination; rotation prohibition yields
        # uniform four; swapping sheet axes yields a vertical optimum.
        known=[
          ([1000,700,400,300,0,0,0,0,0,0,'yes',100],['horizontal',1,1,2,3,5,4,0,20,25,5,8571,'fits']),
          ([1000,700,400,300,0,0,0,0,0,0,'no',100],['horizontal',2,0,2,0,4,4,100,25,25,0,6857,'fits']),
          ([1000,700,1200,1100,0,0,0,0,0,0,'yes',100],['',0,0,0,0,0,0,'','','','',0,'no_fit']),
          ([1100,800,400,300,50,50,50,50,10,10,'yes',100],['horizontal',2,0,2,0,4,4,90,25,25,0,5454,'fits']),
          ([700,1000,400,300,0,0,0,0,0,0,'yes',100],['vertical',1,1,3,2,5,4,0,20,25,5,8571,'fits'])]
        for i in range(1250*scale):
            job=f'J{i:04d}';row,result=known[i%5];inputs.append([job,*row]);outputs.append([job,*result])
        # Engine retains input order; oracle follows that order explicitly.
        return list(reversed(inputs)),list(reversed(outputs))
    if profile=='process_alignment_exact':
        # Independently constructed accepted traces on a small cyclic
        # model. Each receive closes with check or reject. Eighteen
        # stress cases add one permitted note, compensating the shared
        # six model rows so the input count is exactly four times base.
        inputs.extend([['start','','','S','',''],['accept','','','S','',''],['transition','','','S','M','receive'],
                       ['transition','','','M','S','check'],['transition','','','M','S','reject'],['transition','','','S','S','note']])
        for i in range(25*scale):
            case=f'C{i:03d}';inputs.append(['case',case,'','','',''])
            activities=(['note'] if scale==4 and i<18 else [])+[x for k in range(99) for x in ('receive','reject' if (i+k)%3==0 else 'check')]
            state='S'
            for j,act in enumerate(activities,1):
                dest='M' if act=='receive' else 'S'
                inputs.append(['event',case,j,'','',act]);outputs.append([case,j,j,act,state,dest,'matched',0,'','','','']);state=dest
            outputs.append([case,'','','','S','S','summary',0,len(activities),0,0,'conformant_to_model'])
        return list(reversed(inputs)),outputs
    if profile=='payment_subset_exact':
        # Independently known solutions: binary powers have unique subset
        # representations; equal positive balances are ambiguous; even
        # balances cannot sum to an odd payment. Five-group blocks.
        for i in range(25*scale):
            g=f'G{i:03d}';payment=f'{g}-P';ids=[f'{g}-I{j:02d}' for j in range(24)];kind=i%5
            values=[2**j for j in range(24)] if kind<3 else [100]*24 if kind==3 else [2*(j+1) for j in range(24)]
            chosen=[j for j in range(24) if j%4==kind] if kind<3 else []
            target=sum(values[j] for j in chosen) if kind<3 else 100 if kind==3 else 1
            inputs.append(['payment',g,payment,'EUR',target])
            inputs.extend([['invoice',g,inv,'EUR',value] for inv,value in zip(ids,values)])
            if kind<3:
                outputs.extend([[g,payment,'EUR',target,ids[j],values[j],'','unique_exact_candidate'] for j in chosen])
                outputs.append([g,payment,'EUR',target,'','',1,'unique_summary'])
            else:outputs.append([g,payment,'EUR',target,'','',2 if kind==3 else 0,'ambiguous_multiple' if kind==3 else 'no_exact_match'])
        return list(reversed(inputs)),outputs
    if profile=='rental_exact':
        # Complete 40x40 batches. Even batches have unique zero-cost diagonal.
        # Odd batches embed the 2x2 trap: two cross edges cost 2+4,
        # versus 1+100 on the diagonal. Every other non-diagonal costs
        # at least 100, every remaining diagonal is zero. Thus unique
        # optimum is known without reproducing the solver.
        for i in range(5*scale):
            batch=f'B{i:02d}';assets=[f'{batch}-A{j:02d}' for j in range(40)];requests=[f'{batch}-R{j:02d}' for j in range(40)]
            inputs.extend([['asset',batch,a,'',''] for a in assets])
            inputs.extend([['request',batch,'',r,''] for r in requests])
            costs={(0,0):1,(0,1):2,(1,0):4,(1,1):100} if i%2 else {}
            for a in range(40):
                for r in range(40):inputs.append(['compatible',batch,assets[a],requests[r],costs.get((a,r),0 if a==r else 100+a+r)])
            for j,r in enumerate(requests):
                a=1-j if i%2 and j<2 else j
                outputs.append([batch,r,assets[a],costs.get((a,j),0),'','','assigned'])
            outputs.append([batch,'','',6 if i%2 else 0,40,0,'batch_total'])
        return list(reversed(inputs)),outputs
    if profile=='workshop_exact':
        # Independently constructed optima. In odd batches, deadlines force
        # the ascending order with no tardiness. In even batches, J01 before
        # J00 costs 4 cents, otherwise J01 alone costs >=60 cents. Delaying
        # J00 later increases its penalty, and the remaining deadlines then
        # force ascending order. EDD penalty is 61 cents in that case.
        for i in range(5*scale):
            batch=f'B{i:02d}';jobs=[f'J{j:02d}' for j in range(14)]
            if i%2:
                params={j:(2,2*(k+1),3) for k,j in enumerate(jobs)};order=jobs;baseline=0
            else:
                params={jobs[0]:(5,4,1),jobs[1]:(3,5,20),**{j:(1,7+k,20) for k,j in enumerate(jobs) if k>=2}}
                order=[jobs[1],jobs[0],*jobs[2:]];baseline=61
            inputs.extend([[batch,j,*params[j]] for j in jobs]);elapsed=late_total=cost=0
            for seq,j in enumerate(order,1):
                dur,due,weight=params[j];end=elapsed+dur;late=max(0,end-due);fee=late*weight
                outputs.append([batch,seq,j,elapsed,end,due,late,fee,'','','late' if late else 'on_time'])
                elapsed=end;late_total+=late;cost+=fee
            outputs.append([batch,'','','',elapsed,'',late_total,cost,baseline,baseline-cost,'batch_total'])
        return list(reversed(inputs)),outputs
    if profile=='lot_cost_exact':
        # Four independently known optima: setup 3 / holding 1 / unit demand
        # has min 2 cost per period, tie minimum number of 3-period lots;
        # zero setup orders only on demand; zero holding one replenishment;
        # opening stock covering the horizon has no new order.
        for i in range(25*scale):
            sku=f'S{i:03d}';kind=i%4;opening,setup,hold=(0,3,1) if kind==0 else (i%7,0,2) if kind==1 else (i%5,7,0) if kind==2 else (121+i%11,3,2)
            inputs.append(['config',sku,'','',opening,setup,hold]);stock=opening;setup_sum=hold_sum=order_sum=0
            for period in range(1,121):
                inputs.append(['demand',sku,period,1,'','','']);prior=stock
                if kind==0:order=3 if (period-1)%3==0 else 0
                elif kind==1:order=1 if period>opening else 0
                elif kind==2:order=120-opening if period==opening+1 else 0
                else:order=0
                stock=prior+order-1;fee=setup if order else 0;carrying=hold*stock;setup_sum+=fee;hold_sum+=carrying;order_sum+=order
                outputs.append([sku,period,1,prior,order,stock,fee,carrying,fee+carrying,'order' if order else 'no_order'])
            outputs.append([sku,'',120,opening,order_sum,stock,setup_sum,hold_sum,setup_sum+hold_sum,'horizon_total'])
        return list(reversed(inputs)),outputs
    if profile=='cut_exact':
        # Equal weighted pieces fill two, three or four placements exactly.
        # The independent lower bound ceil(total/capacity) equals the trivial
        # consecutive-ID packing, including odd quantities and oversize pieces.
        for i in range(5*scale):
            batch=f'B{i:02d}';per=2+i%3;weight=200+5*i;capacity=per*weight;kerf=1+i%7;trim=5+i%13;stock=capacity+2*trim;length=weight-kerf
            n=15 if i%2 else 16
            inputs.append([batch,'stock','S',stock,kerf,trim])
            for j in range(n):inputs.append([batch,'piece',f'P{j:02d}',length,'',''])
            if n==15:inputs.append([batch,'piece','P15',capacity,'',''])
            for j in range(n):
                bar=j//per+1;used=(j%per+1)*weight
                outputs.append([batch,bar,f'P{j:02d}',length,kerf,used,capacity-used,'allocated'])
                if (j+1)%per==0 or j+1==n:outputs.append([batch,bar,'','',kerf,used,capacity-used,'bar_total'])
            if n==15:outputs.append([batch,'','P15',capacity,kerf,'','','too_long'])
        return list(reversed(inputs)),outputs
    if profile=='delivery_exact':
        # Independently constructed unique optimum: the only path with minimal
        # directed travel follows the cheap chain; any deviation adds >=29
        # minutes, while forced waiting is at most three. On odd routes J11
        # cannot fit the shift; returning from J10 then has exactly one costly leg.
        for i in range(10*scale):
            route=f'R{i:02d}';jobs=[f'J{j:02d}' for j in range(12)];nodes=['D']+jobs
            start=480;end=720;partial=i%2==1;chain=set(zip(nodes,nodes[1:]+['D']))
            inputs.append([route,'shift','D','',start,end,''])
            windows={}
            for j,job in enumerate(jobs):
                opening=800 if partial and j==11 else start+1+i%4 if j==0 else start
                closing=820 if partial and j==11 else end
                duration=1+(i+j)%3;windows[job]=(opening,closing,duration)
                inputs.append([route,'stop',job,'',opening,closing,duration])
            for a in nodes:
                for b in nodes:
                    if a!=b:inputs.append([route,'leg',a,b,'','',1 if (a,b) in chain else 30])
            clock=start
            for seq,job in enumerate(jobs[:11] if partial else jobs,1):
                opening,closing,duration=windows[job];arrival=clock+1;begin=max(arrival,opening);clock=begin+duration
                outputs.append([route,seq,job,1,arrival,begin,clock,begin-arrival,'scheduled'])
            back=30 if partial else 1;returned=clock+back
            outputs.append([route,12 if partial else 13,'D',back,returned,returned,returned,0,'partial_return' if partial else 'complete_return'])
            if partial:outputs.append([route,'','J11','','','','','','not_scheduled'])
        return list(reversed(inputs)),outputs
    if profile=='stock_transfers':
        # The oracle allocates individual units for compact fixture quantities.
        for i in range(1000*scale):
            pool=f'P{i:04d}';n=2+i%4;early=1+i%3;late=2+i%5
            supplies=[('A','2026-12-01',n),('B','2026-12-02',early),('C','2026-12-04',late)]
            demands=[('D','2026-12-02',n+early+1),('E','2026-12-05',late+1)]
            for site,day,q in supplies:inputs.append(['supply',pool,'S','U',site,day,q])
            for site,day,q in demands:inputs.append(['need',pool,'S','U',site,day,q])
            tokens=[(day,site) for site,day,q in supplies for _ in range(q)]
            from collections import Counter
            for dest,deadline,qty in demands:
                chosen=sorted(x for x in tokens if x[0]<=deadline)[:qty]
                for x in chosen:tokens.remove(x)
                for (day,site),take in sorted(Counter(chosen).items()):outputs.append([pool,'S','U',dest,deadline,site,day,take,0,'proposed_transfer'])
                if len(chosen)<qty:outputs.append([pool,'S','U',dest,deadline,'','',0,qty-len(chosen),'uncovered_need'])
        return list(reversed(inputs)),outputs
    if profile=='forecast_bias':
        for i in range(1000*scale):
            family=f'F{i:04d}';pairs=[(0,0),(2+i%5,1),(0,3),(4,7),(9,2)]
            if i%4==0:pairs=[(a,0) for a,b in pairs]
            if i%4==1:pairs=[(0,b) for a,b in pairs]
            for j,(a,b) in enumerate(pairs):inputs.append([family,'UNIT',f'P{j}',a,b])
            fa=sum(a for a,b in pairs);ac=sum(b for a,b in pairs);delta=sum(a-b for a,b in pairs);loss=sum(abs(a-b) for a,b in pairs)
            outputs.append([family,'UNIT',5,fa,ac,delta,loss,int(Fraction(delta*10000,ac)) if ac else '',int(Fraction(loss*10000,ac)) if ac else '', 'computed' if ac else 'no_actual_volume'])
        return list(reversed(inputs)),outputs
    if profile=='hotel_arrivals':
        for i in range(1000*scale):
            hotel=f'H{i:04d}';arrivals=[(3+i%3,6),(2,10),(4,7),(1,8)];cap=40+i%100
            for j,(n,m) in enumerate(arrivals):inputs.append(['arrival',hotel,'2026-12-25','D','S',f'A{j}','08:00','09:00',n,m,0])
            inputs.append(['capacity',hotel,'2026-12-25','D','S','C','08:00','09:00',0,0,cap])
            duration=[m for n,m in arrivals for _ in range(n)];need=sum(duration)
            outputs.append([hotel,'2026-12-25','D','S','08:00','09:00',len(duration),need,cap,max(0,need-cap),'overloaded' if need>cap else 'within_capacity'])
        return list(reversed(inputs)),outputs
    if profile=='wholesale_packs':
        for i in range(5000*scale):
            key=f'L{i:05d}';requested=1+i%31;minimum=5+i%13;pack=1+i%7;available=i%47
            # Enumerate feasible quantities, rather than repeat the production formula.
            quantities=list(range(0,100,pack));candidate=next(n for n in quantities if n>=requested and n>=minimum);maximum=max(n for n in quantities if n<=available)
            status='insufficient_capacity' if candidate>maximum else 'adjustment_proposed' if candidate!=requested else 'compliant'
            inputs.append([key,requested,minimum,pack,available]);outputs.append([key,requested,minimum,pack,available,int(requested<minimum),requested%pack,candidate,maximum,candidate-requested,max(0,candidate-maximum),status])
        return list(reversed(inputs)),outputs
    if profile=='provider_concentration':
        for i in range(1000*scale):
            key=f'R{i:04d}';unit='COL';parts=[3+i%5,4,2+i%4];total=sum(parts);expected=total+(i%2);values=[('A',parts[0]),('B',parts[1]),('C',parts[2])]
            inputs.extend([['total',key,unit,'',key+'T',expected],['volume',key,unit,'A',key+'A0',1],['volume',key,unit,'A',key+'A1',parts[0]-1],['volume',key,unit,'B',key+'B',parts[1]],['volume',key,unit,'C',key+'C',parts[2]]])
            if expected!=total:outputs.append([key,unit,expected,total,3,'','','','','','scope_mismatch']);continue
            ratio=sum((Fraction(n,total)**2 for n in parts),Fraction(0));maximum=max(parts);name=next(k for k,n in values if n==maximum)
            rounded=lambda x:int(x+Fraction(1,2))
            outputs.append([key,unit,expected,total,3,ratio.numerator,ratio.denominator,rounded(10000*ratio),name,rounded(Fraction(10000*maximum,total)),'complete'])
        return list(reversed(inputs)),outputs
    if profile=='estimate_options':
        for i in range(1000*scale):
            key=f'S{i:04d}';mode=i%3;currency='EUR';cost=i%100+100
            inputs.extend([['base',key,currency,'B1','','yes',2,cost],['base',key,currency,'B2','','yes',1,50],['replace',key,currency,'O1','B1','yes',3,cost],['remove',key,currency,'O2','B1' if mode==1 else 'MISSING' if mode==2 else 'B2','yes',0,0],['add',key,currency,'O3','','yes',1,30]])
            base=cost*2+50
            if mode==1:outputs.append([key,currency,2,3,base,'','',0,1,'','B1','conflicting_options'])
            elif mode==2:outputs.append([key,currency,2,3,base,'','',1,0,'O2','','invalid_targets'])
            else:outputs.append([key,currency,2,3,base,cost-20,3*cost+30,0,0,'','','computed'])
        return list(reversed(inputs)),outputs
    if profile=='imposition_geometry':
        # Independent rectangular placement enumeration on small integer grids.
        for i in range(5000*scale):
            job=f'J{i:05d}';rotated=i%2==1;sw=1000+i%30;sh=800;w=200;h=300;bx=10;by=5;gx=5;gy=7;nx=3+i%4;ny=1+i%3;limit=8
            inputs.append([job,'rotated' if rotated else 'normal',sw,sh,50,50,50,50,w,h,bx,by,gx,gy,nx,ny,limit]);aw=sw-100;ah=sh-100;pw,ph=(h+2*by,w+2*bx) if rotated else (w+2*bx,h+2*by)
            cols=sum(x+pw<=aw for x in range(0,aw,pw+gx));lines=sum(y+ph<=ah for y in range(0,ah,ph+gy));ew=max(0,(nx-1)*(pw+gx)+pw-aw);eh=max(0,(ny-1)*(ph+gy)+ph-ah);ec=max(0,nx*ny-limit)
            status={(True,True):'geometry_and_capacity_exceeded',(True,False):'geometry_exceeded',(False,True):'declared_capacity_exceeded',(False,False):'within_declared_geometry'}[bool(ew or eh),bool(ec)]
            outputs.append([job,'rotated' if rotated else 'normal',aw,ah,pw,ph,cols,lines,cols*lines,nx*ny,ew,eh,ec,status])
        return list(reversed(inputs)),outputs
    if profile=='season_coverage':
        # Explicit expected days: enumerate calendars, then collapse equal sets.
        for i in range(1000*scale):
            key=f'P{i:04d}';ranges=[('A',2,5),('B',5,8),('C',6,7),('D',10,10)];horizon=12
            inputs.append(['horizon',key,'FR','','2026-04-01','2026-04-12'])
            inputs.extend([['season',key,'FR',k,f'2026-04-{a:02d}',f'2026-04-{b:02d}'] for k,a,b in ranges])
            segments=[]
            for day in range(1,horizon+1):
                active=tuple(k for k,a,b in ranges if a<=day<=b)
                if segments and segments[-1][2]==active:segments[-1][1]=day
                else:segments.append([day,day,active])
            for a,b,active in segments:outputs.append([key,'FR',f'2026-04-{a:02d}',f'2026-04-{b:02d}',b-a+1,len(active),active[0] if active else '',active[1] if len(active)>1 else '','overlap' if len(active)>1 else 'covered' if active else 'gap'])
        return list(reversed(inputs)),outputs
    if profile=='linen_demand':
        for i in range(1000*scale):
            hotel=f'H{i:04d}';stamp='2026-04-01';d1=i%4;s1=i%3;d2=2;s2=1;total_d=4*d1+2*d2;total_s=2*s1+s2;stock=i%21;total=total_d+total_s
            inputs.extend([['policy',stamp,hotel,'DBL','TOWEL',hotel+'P1',0,0,4,2,0],['policy',stamp,hotel,'SGL','TOWEL',hotel+'P2',0,0,2,1,0],['activity',stamp,hotel,'DBL','',hotel+'A1',d1,s1,0,0,0],['activity',stamp,hotel,'SGL','',hotel+'A2',d2,s2,0,0,0],['capacity',stamp,hotel,'','TOWEL',hotel+'C',0,0,0,0,stock]])
            outputs.append([stamp,hotel,'TOWEL',2,0,0,total_d,total_s,total,stock,stock-total,'shortage' if total>stock else 'sufficient'])
        return list(reversed(inputs)),outputs
    if profile=='operation_dependencies':
        for i in range(1000*scale):
            g=f'G{i:04d}';mode=i%3
            a='done' if mode==0 else 'pending';b='done';c='pending'
            inputs.extend([['operation',g,'A','',a],['operation',g,'B','',b],['operation',g,'C','',c],['dependency',g,'B','A',''],['dependency',g,'C' if mode!=2 else 'A','B','']])
            if mode==0:outputs.extend([[g,'A','done',0,0,0,0,'done'],[g,'B','done',1,0,0,0,'done'],[g,'C','pending',1,0,0,0,'ready']])
            elif mode==1:outputs.extend([[g,'A','pending',0,0,0,0,'ready'],[g,'B','done',1,0,1,0,'state_conflict'],[g,'C','pending',1,0,0,1,'blocked']])
            else:outputs.extend([[g,'A','pending',1,0,0,0,'cycle_or_downstream'],[g,'B','done',1,0,1,0,'cycle_or_downstream'],[g,'C','pending',0,0,0,0,'ready']])
        return list(reversed(inputs)),outputs
    if profile=='delay_dispersion':
        for i in range(1000*scale):
            g=f'G{i:04d}';x=i%31;minimum=4 if i%3==0 else 3;target=30+i%17
            inputs.extend([['policy',g,'AB','ROAD',g+'P','',minimum,target],['observation',g,'AB','ROAD',g+'1',10+x,'',''],['observation',g,'AB','ROAD',g+'2',20+x,'',''],['observation',g,'AB','ROAD',g+'3',30+x,'',''],['observation',g,'AB','ROAD',g+'4','','','']])
            if minimum==4:outputs.append([g,'AB','ROAD',3,1,'','','','',target,'','insufficient_sample'])
            else:outputs.append([g,'AB','ROAD',3,1,10+x,20+x,30+x,30+x,target,30+x-target,'above_target' if 30+x>target else 'meets_target'])
        return list(reversed(inputs)),outputs
    if profile=='scenario_crossover':
        cases=[(100,2,0,8,50,3,'between_integer_volumes'),(100,2,0,7,20,1,'integer_crossing'),(100,2,100,2,'','','identical_costs'),(100,2,0,2,'','','parallel_no_crossing'),(0,2,100,8,'','','no_nonnegative_crossing')]
        for i in range(2500*scale):
            g=f'G{i:04d}';af,av,bf,bv,num,den,status=cases[i%5];volume=i%31;currency='EUR' if i%2 else 'USD';a=af+av*volume;b=bf+bv*volume
            inputs.extend([['a',g,'ORDER',currency,af,av,volume],['b',g,'ORDER',currency,bf,bv,volume]])
            outputs.append([g,'ORDER',currency,volume,a,b,a-b,num,den,status])
        return list(reversed(inputs)),outputs
    if profile=='hotel_pickup':
        for i in range(1000*scale):
            g=f'G{i:04d}';prev=10+i%23;now=5+i%31;target=i%6;delta=now-prev
            inputs.extend([['target','2026-04-04',g+'A','',0,target],['previous','2026-04-04',g+'A','2026-04-01',prev,0],['current','2026-04-04',g+'A','2026-04-03',now,0],['previous','2026-04-04',g+'B','2026-04-01',prev,0],['current','2026-04-04',g+'B','2026-04-03',now,0]])
            outputs.extend([['2026-04-04',g+'A','2026-04-01','2026-04-03',prev,now,delta,target,delta-target,'below_target' if delta<target else 'meets_target'],['2026-04-04',g+'B','2026-04-01','2026-04-03',prev,now,delta,'','','missing_target']])
        return list(reversed(inputs)),outputs
    if profile=='review_circuit':
        for i in range(1000*scale):
            g=f'G{i:04d}';inputs.extend([['expected',g,'R2','A',g+'1'],['expected',g,'R2','B',g+'2'],['recorded',g,'R1','A',g+'3'],['recorded',g,'R2','B',g+'4'],['recorded',g,'R2' if i%2 else 'R1','B',g+'5']])
            outputs.extend([[g,'R2','A','yes',0,1,'stale_only'],[g,'R2','B','yes',2 if i%2 else 1,0 if i%2 else 1,'duplicate_current' if i%2 else 'recorded']])
        return list(reversed(inputs)),outputs
    if profile=='shrinkage':
        for i in range(1000*scale):
            g=f'G{i:04d}';planned=20+i%7;count=15+i%13;a=i%9;b=i%4;identified=a+b;diff=planned-count;short=max(diff,0);unexplained=max(short-identified,0);over=max(identified-short,0);surplus=max(-diff,0)
            inputs.extend([['expected',g,g+'E','ITEM','EA',planned],['count',g,g+'C','ITEM','EA',count],['identified',g,g+'I','ITEM','EA',a],['identified',g,g+'J','ITEM','EA',b],['identified',g,g+'K','OTHER','EA',4]])
            status='declared_exceeds_loss' if over else 'surplus' if surplus else 'unexplained_loss' if unexplained else 'reconciled'
            outputs.extend([[g,'ITEM','EA',planned,count,identified,short,unexplained,over,surplus,status],[g,'OTHER','EA','','',4,'','','','','incomplete_inventory']])
        return list(reversed(inputs)),outputs
    if profile=='rental_group':
        from datetime import datetime
        for i in range(1000*scale):
            g=f'G{i:04d}';slot=(datetime(2026,1,1)+timedelta(minutes=30*i)).strftime('%Y-%m-%dT%H:%MZ');n=i%5
            inputs.extend([['stock',g+'S',slot,'CAM',5+n,0,0],['crew',g+'C',slot,'',0,20+n,0],['request',g+'A',slot,'CAM',3+n,10+n,1],['request',g+'B',slot,'CAM',3,2,2],['request',g+'D',slot,'CAM',1,11,3]])
            outputs.extend([[g+'A',slot,'CAM',3+n,10+n,2,10,'proposed'],[g+'B',slot,'CAM',3,2,2,10,'equipment_short'],[g+'D',slot,'CAM',1,11,2,10,'crew_short']])
        return list(reversed(inputs)),outputs
    if profile=='budget_lot':
        for i in range(1000*scale):
            g=f'G{i:04d}';n=i%7*100;budget=1000
            inputs.extend([['budget',g+'B',g+'L','EUR',budget],['paid',g+'P',g+'L','EUR',300],['committed',g+'C',g+'L','EUR',400],['uncommitted',g+'U',g+'L','EUR',n],['paid',g+'Q',g+'M','USD',50]])
            projection=700+n
            outputs.extend([[g+'L','EUR',budget,300,400,n,projection,budget-projection,'over_budget' if projection>budget else 'within_budget'],[g+'M','USD','',50,0,0,50,'','missing_budget']])
        return list(reversed(inputs)),outputs
    if profile=='bid_scope':
        for i in range(1000*scale):
            g=f'G{i:04d}';n=i%17+1;p=100+i
            inputs.extend([['required',g,'','A','M2','EUR',n,0],['required',g,'','B','EA','EUR',1,0],['bid',g,'S1','A','M2','EUR',n,p],['bid',g,'S1','B','EA','EUR',1,30],['bid',g,'S2','A','M2','USD',n,p]])
            outputs.extend([[g,'S1',2,2,0,0,0,'EUR',n*p+30,'comparable'],[g,'S2',2,1,1,0,1,'EUR','','review_scope']])
        return list(reversed(inputs)),outputs
    if profile=='support_ledger':
        for i in range(1000*scale):
            g=f'P{i:04d}';start=i%11;receipt=5;issued=i%21+1
            inputs.extend([['issued',g+'Z',g,'PAL','2026-02-05',issued],['opening',g+'A',g,'PAL','2026-02-03',start],['received',g+'X',g,'PAL','2026-02-03',7],['received',g+'Y',g,'PAL','2026-02-04',receipt],['issued',g+'W',g+'Q','PAL','2026-02-05',2]])
            balance=start+receipt-issued
            outputs.extend([[g,'PAL','2026-02-03',start,receipt,issued,balance,1,'negative_balance' if balance<0 else 'review_prior_events'],[g+'Q','PAL','','','','','',1,'missing_opening']])
        return inputs,outputs
    if profile=='coverage':
        for i in range(1000*scale):
            g=f'S{i:04d}'
            inputs.extend([['expected',g+'A',g+'1','en-US'],['expected',g+'B',g+'2','de'],['delivered',g+'C',g+'1','EN-us'],['delivered',g+'D',g+'1','en-US'],['delivered',g+'E',g+'3','fr']])
            outputs.extend([[g+'1','en-us','yes',2,'duplicate_delivery'],[g+'2','de','yes',0,'missing'],[g+'3','fr','no',1,'unexpected']])
        return list(reversed(inputs)),outputs
    if profile=='print_reserve':
        for i in range(1000*scale):
            g=f'G{i:04d}';u=i%7;mat=g+'P'
            inputs.extend([['stock',g+'L1',mat,'SHEET','2026-01-01',10+u,0],['stock',g+'L2',mat,'SHEET','2026-01-03',5,0],['job',g+'J1',mat,'SHEET','2026-01-02',8+u,1],['job',g+'J2',mat,'SHEET','2026-01-02',2,1],['job',g+'J3',mat,'SHEET','2026-01-03',4,0]])
            outputs.extend([[g+'J1',mat,'SHEET',g+'L1',9+u,9+u,0,'allocated'],[g+'J2',mat,'SHEET',g+'L1',3,1,2,'allocated'],[g+'J2',mat,'SHEET','',3,0,2,'shortage'],[g+'J3',mat,'SHEET',g+'L2',4,4,0,'allocated']])
        return list(reversed(inputs)),sorted(outputs,key=lambda r:(r[0][-2:]=='J3',r[0],not r[3]))
    if profile=='fefo':
        for i in range(1000*scale):
            g=f'G{i:04d}';u=i%7+1;sku=g+'SKU';a=g+'L1';b=g+'L2';x=g+'R1';y=g+'R2'
            inputs.extend([['lot',b,sku,'EA','2027-01-05',u+2,'yes'],['request',y,sku,'EA','2027-01-05',u,''],['lot',g+'L3',sku,'EA','2027-01-08',100,'no'],['lot',a,sku,'EA','2027-01-03',u,'yes'],['request',x,sku,'EA','2027-01-02',u+1,'']])
            outputs.extend([[x,sku,'EA',a,u,1,'allocated'],[x,sku,'EA',b,1,0,'allocated'],[y,sku,'EA','',0,u,'shortage']])
        return inputs,sorted(outputs,key=lambda r:(r[0][-2:]!='R1',r[0],r[3]))
    if profile=='memory':
        for i in range(1000*scale):
            g=f'G{i:04d}';a='Bonjour '+g;b='Salut '+g
            inputs.extend([['memory',g+'M2','fr','en',a,'Hello '+g,'yes'],['memory',g+'M1','fr','en','  '+a+' ','Hello '+g,'yes'],['memory',g+'M3','fr','en',b,'Hi '+g,'yes'],['memory',g+'M4','fr','en',b,'Hey '+g,'yes'],['request',g+'R1','fr','en',a,'',''],['request',g+'R2','fr','en',b,'',''],['request',g+'R3','fr','de',a,'','']])
            outputs.extend([[g+'R1',g+'M1','Hello '+g,1,'suggestion'],[g+'R2','','',2,'ambiguous'],[g+'R3','','',0,'no_match']])
        return list(reversed(inputs)),outputs
    if profile=='order_match':
        for i in range(1000*scale):
            g=f'P{i:04d}';p=100+i;qty=i%17+1
            inputs.extend([['order',g,'L1','S','EUR',qty+1,p-1],['quote',g,'L1','S','EUR',qty,p],['quote',g,'L2','S','USD',1,100],['order',g,'L2','S','EUR',1,100],['quote',g,'L3','S','EUR',1,100],['order',g,'L4','T','EUR',1,200]])
            outputs.extend([[g,'L1','S','S','EUR','EUR',qty,qty+1,p-qty-1,'quantity+unit_price'],[g,'L2','S','S','USD','EUR',1,1,'','currency'],[g,'L3','S','','EUR','',1,'','','missing_order_line'],[g,'L4','','T','','EUR','',1,'','unexpected_order_line']])
        return list(reversed(inputs)),outputs
    if profile=='carton_fit':
        from itertools import permutations
        for i in range(1000*scale):
            c=f'C{i:04d}';u=i%9
            cartons=[(c+'1',(100+u,80,40),500),(c+'2',(80,70+u,30),300)]
            items=[(c+'A',(60,25,70),200,c),(c+'B',(50,35,90+u),400,c),(c+'C',(100+u,100,40),200,c),(c+'D',(1,1,1),1,c+'U')]
            inputs.extend([['carton',key,c,*dim,limit] for key,dim,limit in cartons])
            for key,dim,mass,cat in items:
                inputs.append(['item',key,cat,*dim,mass]);eligible=[]
                for box,bd,limit in cartons if cat==c else []:
                    if mass<=limit and any(all(x<=y for x,y in zip(rotation,bd)) for rotation in permutations(dim)):
                        eligible.append((bd[0]*bd[1]*bd[2],box))
                if eligible:
                    volume,box=min(eligible);outputs.append([key,box,volume,volume-dim[0]*dim[1]*dim[2],'fits'])
                else:outputs.append([key,'','','','no_fit' if cat==c else 'unknown_category'])
        return inputs,outputs
    if profile=='tag_structure':
        cases=[('<b>bonjour</b>','<b>hello</b>',2,2,'match'),('<a><b>x</b></a>','<b><a>y</a></b>',4,4,'sequence_mismatch'),('<b>x</b>','<b>y',2,'','target_unbalanced'),('<a/>','<a/>',1,1,'match'),('x','<a href=x>y</a>',0,'','target_unsupported_syntax'),('<a><b>x</a></b>','y','','0','source_unbalanced'),('<x/>','<X/>',1,1,'sequence_mismatch')]
        for i in range(5000*scale):
            key=f'T{i:05d}';a,b,n,m,status=cases[i%len(cases)];inputs.append([key,a,b]);outputs.append([key,n,m,status])
        return inputs,outputs
    if profile=='cycle_round':
        pending=[];not_due=[];remaining=9500;review=date(2026,1,20)
        for i in range(5000*scale):
            key=f'P{i:05d}';abc=('A','B','C')[i%3];freq={'A':7,'B':30,'C':90}[abc];minutes=1+i%19
            age=None if i%7==0 else (i*3)%120;last='' if age is None else (review-timedelta(days=age)).isoformat()
            inputs.append([key,'REF',abc,last,review.isoformat(),freq,minutes,9500]);overdue='' if age is None else max(0,age-freq)
            if age is not None and age<freq:not_due.append((abc,key,overdue));continue
            pending.append((age is not None,-int(overdue or 0),abc,key,minutes,overdue))
        for _,neg,abc,key,minutes,overdue in sorted(pending):
            used=minutes if remaining>=minutes else 0;remaining-=used
            outputs.append([key,'REF',abc,overdue,used,remaining,'scheduled' if used else 'deferred'])
        outputs.extend([key,'REF',abc,overdue,0,remaining,'not_due'] for abc,key,overdue in sorted(not_due))
        return list(reversed(inputs)),outputs
    if profile=='portfolio':
        result=[]
        for i in range(1000*scale):
            g=f'S{i:04}';a=g+'A';b=g+'B';x,y,z=[g+j for j in ('R1','R2','R3')];ca=i%2;cb=int(i%3!=0)
            inputs.extend([['agent',a,g,ca,''],['agent',b,g,cb,''],['request',y,g,0,'2026-01-02'],['request',x,g,0,'2026-01-01'],['request',z,g+'U',0,'2026-01-03']])
            # Capacities are zero or one; expected assignments independent of the heap.
            slots=[j for j,n in ((a,ca),(b,cb)) if n]
            for day,key,j in [('2026-01-01',x,0),('2026-01-02',y,1)]:
                result.append((day,key,[key,g,slots[j],0,'proposed'] if j<len(slots) else [key,g,'','','capacity_exhausted']))
            result.append(('2026-01-03',z,[z,g+'U','','','unknown_sector']))
        return inputs,[row for _,_,row in sorted(result)]
    if profile=='buffer':
        for i in range(1000*scale):
            g=f'C{i:04}';slot=[(g+'A',10,40,0),(g+'B',30,35,5),(g+'D',42,60,5),(g+'E',65,75,i%8),(g+'F',74,80,0)]
            inputs.extend([[key,g,start,end,required] for key,start,end,required in reversed(slot)])
            # Exhaustive prior-candidate comparison for each row, not the sweep algorithm.
            for j,(key,start,end,required) in enumerate(slot):
                if not j:continue
                prev=sorted(slot[:j],key=lambda x:(-x[2],x[0]))[0];gap=start-prev[2]
                if gap<required:outputs.append([g,prev[0],key,gap,required,required-gap,'overlap' if gap<0 else 'buffer_short'])
        return inputs,outputs
    if profile=='followup':
        for i in range(5000*scale):
            key=f'Q{i:05}';case=i%5
            values=[
             ('2026-01-01','2026-01-05','',0,3,3,'no','no','2026-01-04',1,'draft_ready'),
             ('2026-01-01','2026-01-05','2026-01-04',1,3,3,'no','no','2026-01-07',0,'waiting'),
             ('2026-01-01','2026-01-05','2026-01-04',1,1,3,'no','no','2026-01-07',0,'limit_reached'),
             ('2026-01-01','2026-01-05','',0,3,3,'yes','no','2026-01-04',0,'answered'),
             ('2026-01-01','2026-01-05','',0,3,3,'no','yes','2026-01-04',0,'closed')][case]
            inputs.append([key,*values[:8]])
            draft='Bonjour, je reviens vers vous au sujet du devis '+key+'. Souhaitez-vous un complément d’information ?' if case==0 else ''
            outputs.append([key,*values[8:],draft])
        return inputs,outputs
    if profile=='repetitions':
        for i in range(1250*scale):
            domain=f'D{i:04d}';a=domain+'A';b=domain+'B';c=domain+'C';d=domain+'D'
            inputs.extend([[a,'fr',domain,'Café','Oui'],[b,'fr',domain,' Café ','Non'],[c,'en',domain,'Café','Other'],[d,'fr',domain,'Café',' Oui ']])
            outputs.append([b,a,'inconsistent_target'])
        return inputs,outputs
    if profile=='retail':
        for i in range(50*scale):
            scope=f'S{i:02d}';eligible=[]
            for day in range(1,101):
                qty=(i*17+day*23)%1000;atypical=(day+i)%5==0;stockout=(day+i)%3==0
                inputs.append([scope,(review-timedelta(days=day)).isoformat(),review.isoformat(),qty,'yes' if atypical else 'no','yes' if stockout else 'no'])
                if day%7==0 and not atypical and not stockout:eligible.append(qty)
            outputs.append([scope,review.isoformat(),len(eligible),median_low(eligible) if eligible else '', 'calculated' if eligible else 'no_comparable_day'])
        return inputs,sorted(outputs,key=lambda row:row[0])
    if profile=='sellable_stock':
        for i in range(2500*scale):
            sku=f'S{i:04d}';p1=10+i%10;p2=15+i%11;u1=3+i%3;u2=4+i%4;physical=p1+p2;unavailable=u1+u2;net=physical-unavailable;display=net+(i%3-1)
            inputs.extend([[sku,'W1',p1,1,1,u1-2,display],[sku,'W2',p2,2,1,u2-3,display]])
            outputs.append([sku,2,physical,unavailable,net,display,display-net,'oversell_risk' if display>net else 'underlisted' if display<net else 'match'])
        return inputs,outputs
    if profile=='dock':
        for i in range(1250*scale):
            dock=f'D{i:04d}';a=dock+'A';b=dock+'B';c=dock+'C';d=dock+'D'
            def stamp(hour):return '2026-12-24T'+hour+':00Z'
            inputs.extend([[dock,a,stamp('08:00'),stamp('10:00')],[dock,b,stamp('09:00'),stamp('09:30')],[dock,c,stamp('09:45'),stamp('11:00')],[dock,d,stamp('11:00'),stamp('12:00')]])
            outputs.extend([[dock,b,a,1800],[dock,c,a,900]])
        return inputs,outputs
    if profile=='otif':
        for i in range(100*scale):
            carrier=f'C{i:03d}';due=[]
            for j in range(50):
                shipment=f'{carrier}S{j:02d}';promised=review+timedelta(days=(j+i)%7-3);ordered=1+j%7
                delivered=min(review,promised+timedelta(days=j%3-1)) if j%5 else None
                received=(ordered if j%2 else max(1,ordered-1)) if delivered else 0
                inputs.append([shipment,carrier,promised.isoformat(),delivered.isoformat() if delivered else '',ordered,received,review.isoformat()])
                if promised<=review:due.append((bool(delivered and delivered<=promised),bool(delivered and received==ordered)))
            outputs.append([carrier,len(due),sum(a for a,b in due),sum(b for a,b in due),sum(a and b for a,b in due)])
        return inputs,outputs
    if profile=='reverse':
        # Oracle enumerates actual eligible weekdays once per project, rather
        # than duplicating the production backward traversal.
        for i in range(1000*scale):
            project=f'P{i:04d}';due=review+timedelta(days=i%15);closed={due-timedelta(days=3),due-timedelta(days=7)}
            durations=(2+i%4,1+i%3,1+i%2)
            for k,duration in enumerate(durations,1):inputs.append([project,'phase',k,f'F{k}',duration,due.isoformat(),''])
            for holiday in sorted(closed):inputs.append([project,'closed','','','',due.isoformat(),holiday.isoformat()])
            eligible=sorted(due-timedelta(days=j) for j in range(40) if (due-timedelta(days=j)).weekday()<5 and due-timedelta(days=j) not in closed)
            days=eligible[-sum(durations):];cursor=0
            for k,duration in enumerate(durations,1):
                chunk=days[cursor:cursor+duration];cursor+=duration;outputs.append([project,k,f'F{k}',chunk[0].isoformat(),chunk[-1].isoformat(),duration])
        return inputs,outputs
    if profile=='facing':
        for i in range(2500*scale):
            shelf=f'S{i:04d}';a=i%8;b=(i+3)%9;aw=100+i%37;bw=150+i%31;cap=500+i%123;used=a*aw+b*bw
            inputs.extend([[shelf,'A',a,aw,cap],[shelf,'B',b,bw,cap]])
            outputs.append([shelf,2,used,cap,max(0,cap-used),max(0,used-cap),'exceeds_capacity' if used>cap else 'within_capacity'])
        return inputs,outputs
    if profile=='waves':
        for i in range(1250*scale):
            sector=f'S{i:04d}';cap=10+i%5;d=review.isoformat();orders=[('A',cap-1),('B',2),('C',cap+1),('D',cap-2)]
            inputs.extend([[sector,d,o,n,cap] for o,n in reversed(orders)])
            outputs.extend([[sector,d,'A',1,cap-1,1,'assigned'],[sector,d,'B',2,2,cap-2,'assigned'],[sector,d,'C','',cap+1,'','oversized_order'],[sector,d,'D',2,cap-2,0,'assigned']])
        return inputs,outputs
    if profile=='quotes':
        for i in range(2000*scale):
            q=f'Q{i:04d}';ref='REF';units=1+i%7;unit=100+i%71;discount=i%11;net=units*unit-discount
            if i%4==0:new=(ref,units,unit,discount,'EUR');changes='';status='match'
            elif i%4==1:new=(ref,units+1,unit,discount,'EUR');changes='units';status='changed'
            elif i%4==2:new=('OTHER',units,unit+1,discount+1,'EUR');changes='reference,unit_cents,discount_cents';status='changed'
            else:new=(ref,units,unit,discount,'USD');changes='currency';status='currency_mismatch'
            a=[ref,units,unit,discount,'EUR'];new_net=new[1]*new[2]-new[3]
            inputs.extend([['old',q,'1',*a],['new',q,'1',*new]])
            outputs.append([q,'1',net,new_net,new_net-net if status!='currency_mismatch' else '',a[4],new[4],changes,status])
        for i in range(1000*scale):
            q=f'R{i:04d}';side='old' if i%2 else 'new';inputs.append([side,q,'1','REF',1,100,0,'EUR'])
            outputs.append([q,'1',100 if side=='old' else '',100 if side=='new' else '',-100 if side=='old' else 100,'EUR' if side=='old' else '','EUR' if side=='new' else '','','removed' if side=='old' else 'added'])
        return inputs,outputs
    if profile=='waitlist':
        for i in range(1000*scale):
            slot=f'S{i:04d}';duration=60+i%20
            # Distinct ordering and precedence across five declared candidates.
            candidates=[('B',duration-1,'yes','yes','2026-12-02'),('A',duration,'yes','yes','2026-12-01'),('C',duration+1,'yes','yes','2026-12-01'),('D',20,'no','yes','2026-12-01'),('E',20,'yes','no','2026-12-01')]
            inputs.extend([[slot,duration,*v] for v in candidates])
            outputs.extend([[slot,'A',1,0,'eligible'],[slot,'B',2,1,'eligible'],[slot,'C','','','duration_exceeds'],[slot,'D','','','correspondence_unconfirmed'],[slot,'E','','','authorization_missing']])
        return inputs,outputs
    for i in range(5000*scale):
        key=f'P{i:05d}'
        if profile=='basket':
            units=1+i%9;unit=100+i%37;shipping=i%23;tax=i%19;discount=i%11
            total=units*unit+200+shipping+tax-discount;reported=total+(i%3-1)
            inputs.extend([[key,'1',units,unit,shipping,tax,discount,reported],[key,'2',2,100,shipping,tax,discount,reported]])
            outputs.append([key,2,units*unit+200,total,reported,reported-total,'match' if reported==total else 'mismatch'])
        elif profile=='asn':
            expected=10+i%7;actual=8+i%11
            inputs.extend([['asn',key,'L'+key,'REF','EA','LOT',expected],['scan',key,'L'+key,'REF','EA','LOT',actual]])
            outputs.append(['L'+key,'REF','EA','LOT',expected,actual,actual-expected,'short' if actual<expected else 'excess' if actual>expected else 'match'])
        elif profile=='promotion':
            gross=1000+i%137;discount=i%73;fees=i%61;cost=700+i%233;threshold=1500+i%1000
            net=gross-discount;contribution=net-fees-cost;ratio=Fraction(contribution,net)*10000
            inputs.append([key,gross,discount,fees,cost,threshold]);outputs.append([key,net,contribution,ratio.__floor__(),'below_threshold' if ratio<threshold else 'within_threshold'])
        elif profile=='dormant':
            qty=i%10;age=i%91;threshold=1+i%60;known=i%4!=0
            inputs.append([key,'REF',qty,(review-timedelta(days=age)).isoformat() if known else '',review.isoformat(),threshold])
            if qty>0 and (not known or age>=threshold):outputs.append([key,'REF',qty,age if known else '', 'dormant' if known else 'unknown_date'])
        elif profile=='delivery':
            promise=review+timedelta(days=i%15-7);estimate=promise+timedelta(days=i%11-5) if i%4 else None;delivered=review if i%5==0 else None
            inputs.append([key,promise.isoformat(),estimate.isoformat() if estimate else '',delivered.isoformat() if delivered else '',review.isoformat()])
            if delivered is None and (promise<review or (estimate is not None and estimate>promise)):
                outputs.append([key,max(0,(review-promise).days),max(0,(estimate-promise).days) if estimate else '', 'overdue' if promise<review else 'estimated_late'])
        elif profile=='returns':
            orders=1+i%250;returned=i% (orders+1);minimum=1+i%99;threshold=i%10001
            inputs.append([key,orders,returned,minimum,threshold]);ratio=Fraction(returned,orders)*10000
            outputs.append([key,orders,returned,int(ratio) if orders>=minimum else '', 'insufficient_volume' if orders<minimum else 'above_threshold' if ratio>threshold else 'within_threshold'])
        elif profile=='variables':
            cases=[('Bonjour {nom} %1$d %2$s %%','Hello %2$s {nom} %1$d %%',0,0),('{x} {x} %d','{x} %d',1,0),('%s %1$d','%1$s %d',2,2),('100%% {a}','100%% {a} {b}',0,1)]
            source,target,missing,extra=cases[i%len(cases)];inputs.append([key,source,target]);outputs.append([key,missing,extra,'mismatch' if missing or extra else 'match'])
        elif profile=='numbers':
            cases=[('Lot 001 10 10','Batch 10 001 10',0,0),('Lot 12 12','Lot 12',1,0),('Article 001','Article 1',1,1),('Version 7','Version 7 11',0,1)]
            source,target,missing,extra=cases[i%len(cases)];inputs.append([key,source,target]);outputs.append([key,missing,extra,'mismatch' if missing or extra else 'match'])
        elif profile=='paid_orders':
            age=i%20;limit=i%7;ordered=1+i%19;prepared=i% (ordered+1);payment=('confirmed','pending','refunded','cancelled')[i%4]
            inputs.append([key,payment,(review-timedelta(days=age)).isoformat(),review.isoformat(),limit,ordered,prepared])
            if payment=='confirmed' and age>limit and prepared<ordered:outputs.append([key,ordered-prepared,age-limit,'urgent_unstarted' if not prepared else 'urgent_partial'])
        elif profile=='replenishment':
            usage=i%20;lead=i%11;safety=i%19;available=i%31;inbound=i%13;multiple=1+i%7;target=usage*lead+safety;projected=available+inbound;shortage=max(0,target-projected);order=ceil(Fraction(shortage,multiple))*multiple
            inputs.append([key,usage,lead,safety,available,inbound,multiple]);outputs.append([key,usage*lead,target,projected,shortage,order,order-shortage])
        elif profile=='refund':
            paid=1+i%2000;refunded=i%2500;proposed=1+i%1000;required=i%3==0;confirmed=i%5==0
            inputs.append([key,paid,refunded,proposed,'yes' if required else 'no','yes' if confirmed else 'no'])
            excess=max(0,refunded+proposed-paid);missing=required and not confirmed
            outcomes={(True,True):'exceeds_limit_and_return_unconfirmed',(True,False):'exceeds_limit',(False,True):'return_unconfirmed',(False,False):'within_recorded_limit'}
            outputs.append([key,max(0,paid-refunded),excess,outcomes[bool(excess),missing]])
        elif profile=='conversion':
            pv=i%300;cv=(i*17)%331;po=i%(pv+1);co=i%(cv+1);minimum=1+i%100;tol=(i*3)%10001
            inputs.append([key,pv,po,cv,co,minimum,tol])
            if min(pv,cv)<minimum:outputs.append([key,pv,cv,'','insufficient_volume'])
            else:
                drop=max(Fraction(0),10000*(Fraction(po,pv)-Fraction(co,cv)))
                outputs.append([key,pv,cv,int(drop),'drop_exceeds_tolerance' if drop>tol else 'within_tolerance'])
        elif profile=='density':
            pw=1+i%3500;ph=1+(i*17)%4000;w=1+i%2540;h=1+(i*11)%2032;target=150+i%451
            inputs.append([key,'IMAGE',pw,ph,w,h,target]);x=Fraction(pw*254,w);y=Fraction(ph*254,h)
            status={(True,True):'below_both',(True,False):'below_width',(False,True):'below_height',(False,False):'within_target'}[x<target,y<target]
            outputs.append([key,'IMAGE',int(x),int(y),target,status])
        else:raise ValueError('unknown product profile')
    return inputs,outputs

def verify_exact_product(state,profile,now=None,scale=1):
    """Execute only exact repository-owned code from an admitted immutable ZIP."""
    import csv,sys,subprocess,tempfile
    import build_utilities
    now=time.time() if now is None else now
    name,workflow,identity_key,digest=profile
    sku='FLUX-PY-INNOV-'+identity_key
    state=Path(state).resolve();root=state/'output'/'utilities';path=root/(sku+'.zip')
    if root.resolve()!=root or path.resolve()!=path or not path.is_file():return None
    before=identity(path)
    if not 0<before[2]<=MAX_ARCHIVE:return None
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=digest:return None
    with zipfile.ZipFile(path) as z:
        names=z.namelist();required={'app.py','launcher.py','START.bat','example.csv','GUIDE-FR.txt','README.txt'}
        if set(names)!=required or len(names)!=len(required) or any(stat.S_ISLNK(i.external_attr>>16) or i.file_size>MAX_SOURCE for i in z.infolist()) or z.testzip():return None
        code=z.read('app.py');launcher=z.read('launcher.py');example=z.read('example.csv')
        if launcher!=build_utilities.PROFESSION_LAUNCHER.encode('utf8') or z.read('START.bat')!=b'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 launcher.py\r\npause\r\n':return None
        if not all(source_provenance(state,sku,code).values()):return None
        header,columns,fixture,expected,body=profile_definition(workflow)
        if code!=build_utilities.source(header,columns,body).encode('utf8') or example!=(header+'\n'+fixture).encode('utf8'):return None
        if not z.read('GUIDE-FR.txt').strip():return None
    if identity(path)!=before:return None
    rows,oracle=independent_workload(name,scale)
    with tempfile.TemporaryDirectory(dir=state) as d:
        work=Path(d);app=work/'app.py';app.write_bytes(code);(work/'launcher.py').write_bytes(launcher);(work/'example.csv').write_bytes(example)
        src=work/'workload.csv';dst=work/'qualified.csv'
        with src.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows([header.split(',')]+rows)
        original=hashlib.sha256(src.read_bytes()).hexdigest()
        start=time.perf_counter()
        result=subprocess.run([sys.executable,'-X','utf8','-I',str(work/'launcher.py')],input=str(src)+'\n'+str(dst)+'\n',text=True,encoding='utf-8',errors='replace',cwd=work,capture_output=True,timeout=60)
        ms=round((time.perf_counter()-start)*1000)
        if result.returncode or not dst.is_file():raise ValueError('launcher acceptance failed')
        with dst.open(encoding='utf8',newline='') as f:
            if list(csv.reader(f))!=[columns.split(',')]+[[str(v) for v in row] for row in oracle]:raise ValueError('independent oracle mismatch')
        if hashlib.sha256(src.read_bytes()).hexdigest()!=original:raise ValueError('input modified')
        duplicate=work/'duplicate.csv'
        with duplicate.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([header.split(',')]+[rows[0],rows[0]])
        bad=work/'bad.csv';r=subprocess.run([sys.executable,'-I',str(app),str(duplicate),str(bad)],cwd=work,capture_output=True,timeout=20)
        if r.returncode==0 or bad.exists():raise ValueError('unsafe duplicate accepted')
        dest_original=hashlib.sha256(dst.read_bytes()).hexdigest()
        r=subprocess.run([sys.executable,'-I',str(app),str(src),str(dst)],cwd=work,capture_output=True,timeout=20)
        if r.returncode==0 or hashlib.sha256(dst.read_bytes()).hexdigest()!=dest_original:raise ValueError('unsafe overwrite accepted')
    if identity(path)!=before:return None
    return {'revision':PRODUCT_QUALITY_REVISION,'profile':name,'sku':sku,'sha256':digest,'status':'technical_passed','input_rows':len(rows),'expected_rows':len(oracle),'runtime_ms':ms,'windows':sys.platform=='win32','checks':6,'updated_at':int(now),'payment_enabled':False}

# The local catalogue grows with actual production. Re-reading and parsing it
# once per profile made the diagnostic and qualification lanes progressively
# slower, and the old 2 MB reader stopped all dynamic profiles at that size.
# Cache only the small set of registered qualification rows, never raw archives
# or public data beyond the private process, and invalidate by file identity.
MAX_QUALIFICATION_CATALOG_BYTES=16*1024**2
_qualification_catalog_cache=None

def qualification_catalog_row(state,sku):
    global _qualification_catalog_cache
    path=Path(state).resolve()/'public-catalog.json'
    wanted=frozenset('FLUX-PY-INNOV-'+definition[2] for definition in PRODUCT_PROFILES if definition[3] is None)|{sku}
    try:
        if path.is_symlink() or path.resolve()!=path:return None
        before=identity(path)
        if not path.is_file() or not 0<before[2]<=MAX_QUALIFICATION_CATALOG_BYTES:return None
        cache_key=(path,before,wanted,MAX_QUALIFICATION_CATALOG_BYTES)
        if _qualification_catalog_cache is not None and _qualification_catalog_cache[0]==cache_key:
            return _qualification_catalog_cache[1].get(sku)
        # Clear an older cache before a potentially failed parse; do not retain
        # stale approvals after a replacement, deletion, or malformed file.
        _qualification_catalog_cache=None
        def unique_pairs(pairs):
            obj={}
            for key,value in pairs:
                if key in obj:raise ValueError('duplicate catalogue field')
                obj[key]=value
            return obj
        with path.open('rb') as stream:
            raw=stream.read(MAX_QUALIFICATION_CATALOG_BYTES+1)
        if len(raw)!=before[2] or len(raw)>MAX_QUALIFICATION_CATALOG_BYTES or identity(path)!=before:return None
        data=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique_pairs)
        if not isinstance(data,dict) or not isinstance(data.get('products'),list):return None
        selected={};duplicates=set()
        for row in data['products']:
            if not isinstance(row,dict):continue
            key=row.get('sku')
            if not isinstance(key,str) or key not in wanted:continue
            if key in selected:
                duplicates.add(key)
            else:
                selected[key]={k:row.get(k) for k in ('sku','sha256','status','family','payment_enabled')}
        for key in duplicates:selected.pop(key,None)
        if identity(path)!=before:return None
        _qualification_catalog_cache=(cache_key,selected)
        return selected.get(sku)
    except (OSError,ValueError,TypeError,RuntimeError,RecursionError):return None

def resolve_profile(state,profile):
    """For a new design bind the immutable SHA only after real fabrication and local inventory."""
    name,workflow,key,digest=profile
    if digest is not None:return profile
    import sqlite3,build_utilities
    from contextlib import closing
    state=Path(state).resolve();sku='FLUX-PY-INNOV-'+key
    row=qualification_catalog_row(state,sku)
    if row is None:return None
    digest=row.get('sha256')
    if row.get('status')!='fixture_tested' or row.get('payment_enabled') is not False or row.get('family')!='Python' or not isinstance(digest,str) or not re.fullmatch(r'[a-f0-9]{64}',digest):return None
    h,c,f,e,body=profile_definition(workflow)
    source_hash=hashlib.sha256(build_utilities.source(h,c,body).encode('utf8')).hexdigest()
    try:
        db_path=state/'titan-queue.db'
        if db_path.resolve()!=db_path or not db_path.is_file():return None
        with closing(sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
            records=db.execute("SELECT spec FROM titan_tasks WHERE state='built' AND artifact_sha256=?",(digest,)).fetchall()
            if workflow in AUTONOMOUS_PROFILE_KINDS:
                import titan_innovation
                contract={'kind':AUTONOMOUS_PROFILE_KINDS[workflow]}
                admitted=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(key.lower(),)).fetchone()
                if not admitted or admitted[0]!=json.dumps(contract,sort_keys=True,separators=(',',':')) or not titan_innovation.capability_verified(db,key.lower(),contract,(h,c,f,e,body)):
                    return None
        if len(records)!=1:return None
        spec=json.loads(records[0][0])
        if spec.get('generator')!='utility' or spec.get('generator_version')!=source_hash:return None
    except (OSError,ValueError,TypeError,AttributeError,sqlite3.Error):return None
    return name,workflow,key,digest

def exact_receipt_identity(record, name, key, digest):
    return (isinstance(record,dict) and record.get('profile')==name and
            record.get('sku')=='FLUX-PY-INNOV-'+key and record.get('sha256')==digest)

def recent_exact_failure(record, name, key, digest, now):
    """A retry delay belongs only to the same failed archive and a sane clock."""
    if not exact_receipt_identity(record,name,key,digest) or record.get('status')!='technical_failed':return False
    updated=record.get('updated_at')
    return type(updated) is int and 0<=now-updated<3600

def qualify_one_product(state,settings):
    """One bounded exact product per cycle; successful receipts persist by SHA."""
    import factory_control
    state=Path(state).resolve();p=state/'product-qualification.json';old=receipt_ledger(p,PRODUCT_QUALITY_REVISION,allow_missing=True)
    if old is None:
        logging.warning('FLUX qualification ledger unreadable; existing receipts preserved')
        return
    records=old['products']
    if not factory_control.enabled(settings,'inventory_and_publication'):return
    snapshot=factory_control.resource_snapshot(state)
    if (snapshot.get('available_memory_bytes') or 0)<3*factory_control.GIB or snapshot.get('disk_free_bytes',0)<2*factory_control.GIB:return
    for definition in PRODUCT_PROFILES:
        profile=resolve_profile(state,definition)
        if profile is None:continue
        name,_,key,digest=profile;record=records.get(name,{})
        if exact_receipt_identity(record,name,key,digest) and record.get('status')=='technical_passed':continue
        # Revisions must not inherit another archive's failure or a corrupt/future timestamp.
        if recent_exact_failure(record,name,key,digest,time.time()):continue
        try:result=verify_exact_product(state,profile)
        except (OSError,ValueError,TypeError,RuntimeError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
            result={'profile':name,'sku':'FLUX-PY-INNOV-'+key,'sha256':digest,'status':'technical_failed','error':type(exc).__name__,'updated_at':int(time.time()),'payment_enabled':False}
        if result is None:continue
        records[name]=result
        if not write_receipt_ledger(p,PRODUCT_QUALITY_REVISION,records):logging.warning('FLUX qualification ledger update withheld; existing receipts preserved')
        return
    # Only use a cycle without ordinary qualification work. Stress is local,
    # serial and recorded separately, preserving all prior exact receipts.
    qualify_stress(state,records)

STRESS_REVISION=1
def qualify_stress(state,baseline):
    import factory_control
    state=Path(state).resolve();path=state/'product-stress.json'
    previous=receipt_ledger(path,STRESS_REVISION,allow_missing=True)
    if previous is None:
        logging.warning('FLUX stress ledger unreadable; existing receipts preserved')
        return
    records=previous['products']
    for definition in PRODUCT_PROFILES:
        profile=resolve_profile(state,definition)
        if profile is None:continue
        name,_,key,digest=profile
        base=baseline.get(name,{})
        if not exact_receipt_identity(base,name,key,digest) or base.get('status')!='technical_passed':continue
        old=records.get(name,{})
        if exact_receipt_identity(old,name,key,digest) and old.get('status')=='technical_passed':continue
        if recent_exact_failure(old,name,key,digest,time.time()):continue
        try:result=verify_exact_product(state,profile,scale=4)
        except (OSError,ValueError,TypeError,RuntimeError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
            result={'profile':name,'sku':'FLUX-PY-INNOV-'+key,'sha256':digest,'status':'technical_failed','error':type(exc).__name__,'updated_at':int(time.time()),'payment_enabled':False}
        if result is None:continue
        records[name]=result
        if not write_receipt_ledger(path,STRESS_REVISION,records):logging.warning('FLUX stress ledger update withheld; existing receipts preserved')
        return

def product_stress_snapshot(state,now):
    """Only private, bounded, archive-bound aggregate and last exact receipt."""
    state=Path(state).resolve();doc=receipt_ledger(state/'product-stress.json',STRESS_REVISION)
    if doc is None:return None
    records=doc.get('products',{})
    if not isinstance(records,dict):return None
    valid=[];failed=0
    for definition in PRODUCT_PROFILES:
        profile=resolve_profile(state,definition)
        if profile is None:continue
        name,_,key,digest=profile;r=records.get(name,{})
        if not isinstance(r,dict) or r.get('sha256')!=digest or r.get('sku')!='FLUX-PY-INNOV-'+key:continue
        path=state/'output'/'utilities'/(r['sku']+'.zip')
        try:
            if path.resolve()!=path or not path.is_file() or not 0<path.stat().st_size<=MAX_ARCHIVE:continue
            before=identity(path)
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:continue
            if identity(path)!=before:continue
        except (OSError,ValueError):continue
        if r.get('status')=='technical_failed':failed+=1;continue
        if r.get('status')!='technical_passed' or not all(type(r.get(k)) is int and 0<=r[k]<=1000000 for k in ('input_rows','expected_rows','runtime_ms','checks')) or type(r.get('windows')) is not bool or type(r.get('updated_at')) is not int:continue
        valid.append(r)
    if not valid and not failed:return None
    last=max(valid,key=lambda r:r['updated_at']) if valid else None
    return {'v':1,'kind':'product_stress','t':int(now),'revision':STRESS_REVISION,
            'passed':len(valid),'windows':sum(r['windows'] for r in valid),'failed':failed,'expected':len(PRODUCT_PROFILES),
            'rows':sum(r['input_rows'] for r in valid),'results':sum(r['expected_rows'] for r in valid),
            'max_ms':max((r['runtime_ms'] for r in valid),default=0),
            'last':[last[k] for k in ('profile','sha256','input_rows','expected_rows','runtime_ms','checks','windows')] if last else []}

def product_quality_snapshot(state,now,group=0):
    """Bound the encrypted proofs; preserve the first cohort and its receipts."""
    groups=((0,3,"product_quality"),(3,6,"product_quality_next"),(6,10,"product_quality_extra"),(10,13,"product_quality_fourth"),(13,17,"product_quality_fifth"),(17,20,"product_quality_new"),(20,23,"product_quality_new_next"),(23,26,"product_quality_new_third"),(26,29,"product_quality_new_fourth"),(29,32,"product_quality_new_fifth"),(32,35,"product_quality_new_sixth"),(35,38,"product_quality_new_seventh"),(38,41,"product_quality_new_eighth"),(41,44,"product_quality_new_ninth"),(44,47,"product_quality_new_tenth"),(47,50,"product_quality_new_eleventh"),(50,53,"product_quality_new_twelfth"),(53,54,"product_quality_new_thirteenth"),(54,55,"product_quality_new_fourteenth"),(55,56,"product_quality_new_fifteenth"),(56,57,"product_quality_new_sixteenth"),(57,58,"product_quality_new_seventeenth"),(58,59,"product_quality_new_eighteenth"),(59,60,"product_quality_new_nineteenth"),(60,61,"product_quality_new_twentieth"),(61,62,"product_quality_new_twentyfirst"),(62,63,"product_quality_new_twentysecond"),(63,64,"product_quality_new_twentythird"),(64,65,"product_quality_new_twentyfourth"),(65,66,"product_quality_new_twentyfifth"),(66,67,"product_quality_new_twentysixth"),(67,68,"product_quality_new_twentyseventh"),(68,69,"product_quality_new_twentyeighth"),(69,70,"product_quality_new_twentyninth"),(70,71,"product_quality_new_thirtieth"),(71,72,"product_quality_new_thirtyfirst"),(72,73,"product_quality_new_thirtysecond"),(73,74,"product_quality_new_thirtythird"),(74,75,"product_quality_new_thirtyfourth"),(75,76,"product_quality_new_thirtyfifth"),(76,77,"product_quality_new_thirtysixth"),(77,78,"product_quality_new_thirtyseventh"),(78,79,"product_quality_new_thirtyeighth"),(79,80,"product_quality_new_thirtyninth"),(80,81,"product_quality_new_fortieth"),(81,82,"product_quality_new_fortyfirst"),(82,83,"product_quality_new_fortysecond"),(83,84,"product_quality_new_fortythird"),(84,85,"product_quality_new_fortyfourth"),(85,86,"product_quality_new_fortyfifth"))
    if type(group) is not int or not 0<=group<len(groups):return None
    start,end,kind=groups[group]
    data=receipt_ledger(Path(state)/'product-qualification.json',PRODUCT_QUALITY_REVISION)
    if data is None:return None
    records=data.get('products',{});result=[]
    if not isinstance(records,dict):return None
    root=Path(state).resolve()/'output'/'utilities'
    for definition in PRODUCT_PROFILES[start:end]:
        resolved=resolve_profile(state,definition)
        if resolved is None:continue
        name,_,key,digest=resolved
        r=records.get(name,{})
        if not isinstance(r,dict) or r.get('sha256')!=digest or r.get('sku')!='FLUX-PY-INNOV-'+key:continue
        # A cached success is never evidence for a subsequently replaced archive.
        try:
            path=root/('FLUX-PY-INNOV-'+key+'.zip')
            if root.resolve()!=root or path.resolve()!=path or not path.is_file() or not 0<path.stat().st_size<=MAX_ARCHIVE:continue
            before=identity(path)
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:continue
            with zipfile.ZipFile(path) as z:
                if not 0<z.getinfo('app.py').file_size<=MAX_SOURCE or not all(source_provenance(Path(state).resolve(),r['sku'],z.read('app.py')).values()):continue
            if identity(path)!=before:continue
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile):continue
        if r.get('status')=='technical_passed' and all(type(r.get(k)) is int and 0<=r[k]<=1000000 for k in ('input_rows','expected_rows','runtime_ms','checks')) and type(r.get('windows')) is bool:
            result.append([name,digest,r['input_rows'],r['expected_rows'],r['runtime_ms'],r['checks'],r['windows']])
    return {'v':1,'kind':kind,'t':int(now),'revision':PRODUCT_QUALITY_REVISION,'receipts':result} if result else None
