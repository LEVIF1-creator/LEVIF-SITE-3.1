"""Read-only proof of an exact generated utility, without transmitting its contents."""
import hashlib
import json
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


# Three genuine, previously published systems: exact immutable archive identities.
# This is a technical acceptance receipt, not a licence, release or sale approval.
PRODUCT_QUALITY_REVISION=1
PRODUCT_PROFILES=(
    ('basket','ECOM-BASKET-LINE-RECONCILIATION','1B8895B0A4E999F326B89B398D370A5A22DBC38DC73886D8A1F5AC3B57A90E06','08f07684e265228fdd6a9e47472c98695e0378fb0f0fbde205c29d9bf0df5ac9'),
    ('asn','LOGISTICS-ASN-SCAN-RECONCILIATION','F17B125BE9415CFB6308F09F796309E4AF133208F33AA66053A5281A48366573','237adf421c7a81fceaa240d39f1ca84f27f7efe726b2caa2b165009801494355'),
    ('promotion','ECOM-PROMOTION-MARGIN','E8FE476E5A4B787D39EF75D31B2DD112967A6CC98CF6FDB24D80EABA141B4CD4','c9b002d8795973424834e16ea41b2a071212be1ce07f54c685a821189af0e8ea'),
)

def independent_workload(profile):
    """Independent integer/Fraction oracle, 5000 or 10000 rows. No user data."""
    from fractions import Fraction
    inputs=[];outputs=[]
    for i in range(5000):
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
        else:raise ValueError('unknown product profile')
    return inputs,outputs

def verify_exact_product(state,profile,now=None):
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
        header,columns,fixture,expected,body=build_utilities.CURATED_WORKFLOWS[workflow]
        if code!=build_utilities.source(header,columns,body).encode('utf8') or example!=(header+'\n'+fixture).encode('utf8'):return None
        if not z.read('GUIDE-FR.txt').strip():return None
    if identity(path)!=before:return None
    rows,oracle=independent_workload(name)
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

def qualify_one_product(state,settings):
    """One bounded exact product per cycle; successful receipts persist by SHA."""
    import factory_control
    state=Path(state).resolve();p=state/'product-qualification.json';old=read(p,65536)
    records=old.get('products',{}) if old.get('revision')==PRODUCT_QUALITY_REVISION else {}
    if not isinstance(records,dict):records={}
    if not factory_control.enabled(settings,'inventory_and_publication'):return
    snapshot=factory_control.resource_snapshot(state)
    if (snapshot.get('available_memory_bytes') or 0)<3*factory_control.GIB or snapshot.get('disk_free_bytes',0)<2*factory_control.GIB:return
    for profile in PRODUCT_PROFILES:
        name,_,key,digest=profile;record=records.get(name,{})
        if not isinstance(record,dict):record={}
        if record.get('sha256')==digest and record.get('status')=='technical_passed':continue
        # Never skip a failed proof silently; retry at most once per hour.
        if record.get('status')=='technical_failed' and time.time()-record.get('updated_at',0)<3600:continue
        try:result=verify_exact_product(state,profile)
        except (OSError,ValueError,TypeError,RuntimeError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
            result={'profile':name,'sku':'FLUX-PY-INNOV-'+key,'sha256':digest,'status':'technical_failed','error':type(exc).__name__,'updated_at':int(time.time()),'payment_enabled':False}
        if result is None:continue
        records[name]=result
        factory_control.atomic_json(p,{'revision':PRODUCT_QUALITY_REVISION,'products':records})
        return

def product_quality_snapshot(state,now):
    """Send enum-only compact receipts for the exact three predefined identities."""
    data=read(Path(state)/'product-qualification.json',65536)
    if data.get('revision')!=PRODUCT_QUALITY_REVISION:return None
    records=data.get('products',{});result=[]
    if not isinstance(records,dict):return None
    root=Path(state).resolve()/'output'/'utilities'
    for name,_,key,digest in PRODUCT_PROFILES:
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
    return {'v':1,'kind':'product_quality','t':int(now),'revision':PRODUCT_QUALITY_REVISION,'receipts':result} if result else None
