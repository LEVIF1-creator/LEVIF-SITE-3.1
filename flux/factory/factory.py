"""LEVIF FLUX TITAN Factory — local supervisor, conservative qualification."""
import argparse, shutil, concurrent.futures, hashlib, json, os, sqlite3, subprocess, sys, time, zipfile
from pathlib import Path
import factory_control as control_api
ROOT=Path(__file__).resolve().parents[2]
STATE=Path(os.environ.get("FLUX_TITAN_DATA",str(ROOT/"TITAN-DATA")))
import re
import stat
import unicodedata
import zipfile

_DEVICES = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]|CONIN\$|CONOUT\$)", re.I)

def inspect_members(z, *, max_members=10000, max_uncompressed=100_000_000):
    entries = z.infolist()
    if not entries or len(entries) > max_members:
        raise ValueError("archive member count outside limits")
    if sum(i.file_size for i in entries) > max_uncompressed:
        raise ValueError("archive too large")
    seen = set()
    prefixes = {}
    files = set()
    directories = set()
    for i in entries:
        name = i.orig_filename
        kind = stat.S_IFMT(i.external_attr >> 16)
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError("archive contains non-regular member")
        if kind == stat.S_IFDIR and not i.is_dir() or kind == stat.S_IFREG and i.is_dir():
            raise ValueError("archive member type mismatch")
        if i.flag_bits & 1:
            raise ValueError("password-encrypted ZIP member")
        if i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ValueError("unsupported portable ZIP compression")
        parts = (name[:-1] if i.is_dir() else name).split("/")
        for part in parts:
            if (not part or part in (".","..") or part.endswith((" ", "."))
                or any(c in '<>:"\\|?*' or ord(c)<32 or ord(c)==127 for c in part)
                or _DEVICES.fullmatch(part.split(".")[0].rstrip(" "))
                or len(part.encode("utf-16-le"))//2>255):
                raise ValueError("unsafe or nonportable archive path")
        normalized = tuple(unicodedata.normalize("NFC", p).casefold() for p in parts)
        if normalized in seen:
            raise ValueError("duplicate or colliding archive paths")
        seen.add(normalized)
        for pos in range(1,len(parts)+1):
            key = normalized[:pos]
            original = tuple(parts[:pos])
            if key in prefixes and prefixes[key] != original:
                raise ValueError("case or Unicode path collision")
            prefixes[key] = original
        if any(normalized[:n] in files for n in range(1,len(normalized))):
            raise ValueError("archive file used as directory")
        if i.is_dir():
            if normalized in files:
                raise ValueError("archive file/directory collision")
            directories.add(normalized)
        else:
            if normalized in directories:
                raise ValueError("archive file/directory collision")
            files.add(normalized)
        directories.update(normalized[:n] for n in range(1,len(normalized)))
    return [i.filename for i in entries]


def discover():
    return sorted((ROOT/"flux"/"telechargements"/"packs").glob("*.zip"))
def inspect(p):
    """Validate path portability and ZIP integrity before any qualification."""
    def identity(st):
        return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    path_before=identity(p.stat())
    with p.open("rb") as f:
        before=identity(os.fstat(f.fileno()))
        with zipfile.ZipFile(f) as z:
            names=inspect_members(z)
            if z.testzip(): raise ValueError("CRC failure")
        f.seek(0)
        digest=hashlib.sha256()
        for chunk in iter(lambda: f.read(1024*1024),b""): digest.update(chunk)
        # Windows stat(path) and fstat(handle) can report different ctime
        # values for the same file. Compare like with like, and reopen the
        # path to verify that it still designates the very same file handle.
        with p.open("rb") as current:
            if (before!=identity(os.fstat(f.fileno()))
                or before!=identity(os.fstat(current.fileno()))
                or path_before!=identity(p.stat())):
                raise ValueError("archive changed during inspection")
    return {"sha256":digest.hexdigest(),"files":len(names),"python":sum(n.endswith(".py") for n in names),"status":"archive_checked_not_runtime_qualified"}
def privacy_gate(z):
    """Conservative screening; never expose matched secret values."""
    import re, io
    patterns={
        "github_token":r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})",
        "stripe_secret":r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{12,}",
        "private_key":r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----",
        "personal_path":r"(?i)(?:[A-Z]:[\\\\/]Users[\\\\/]|/home/[^/\\s]+/)",
    }
    blocked={".env",".netrc","credentials.json","secrets.json","id_rsa","id_ed25519","factory.db"}
    text_ext={".py",".js",".json",".txt",".md",".html",".csv",".yaml",".yml",".ini",".toml",".bat",".ps1",".xml",".log",".cfg",".sh",".psm1",".sql",".jsonl",".svg",".ts",".tsx",".jsx",".cjs",".mjs",".css",".conf",".properties"}
    budget={"members":10000,"bytes":100_000_000}
    def scan(current,depth):
        inspect_members(current,max_members=budget["members"],max_uncompressed=budget["bytes"])
        entries=current.infolist()
        budget["members"]-=len(entries)
        budget["bytes"]-=sum(i.file_size for i in entries)
        for i in entries:
            name=Path(i.filename).name.lower()
            if name in blocked or name.startswith(".env.") and name!=".env.example" or name.endswith((".pem",".pfx",".p12",".session")):
                raise ValueError("privacy gate: restricted file type")
            if i.is_dir(): continue
            with current.open(i) as member: magic=member.read(4)
            nested=name.endswith(".zip") or magic in (b"PK\x03\x04",b"PK\x05\x06",b"PK\x07\x08")
            if nested:
                if depth>=2:raise ValueError("privacy gate: nested archive depth")
                with zipfile.ZipFile(io.BytesIO(current.read(i))) as child:scan(child,depth+1)
            elif name.endswith((".7z",".rar",".tar",".gz",".tgz",".xz",".bz2",".zst")):
                raise ValueError("privacy gate: unsupported nested archive")
            elif Path(name).suffix in text_ext or name==".env.example":
                raw=current.read(i)
                data=raw.decode("utf-8-sig",errors="replace")
                for label,pattern in patterns.items():
                    if re.search(pattern,data):raise ValueError("privacy gate: "+label)
    scan(z,0)
def windows_change_time(stream):
    """Python 3.12 st_ctime on Windows is creation time, not change time."""
    try:
        import ctypes,msvcrt
        from ctypes import wintypes
        class BasicInfo(ctypes.Structure):
            _fields_=[('creation',ctypes.c_longlong),('access',ctypes.c_longlong),
                      ('write',ctypes.c_longlong),('change',ctypes.c_longlong),('attributes',wintypes.DWORD)]
        fn=ctypes.WinDLL('kernel32',use_last_error=True).GetFileInformationByHandleEx
        fn.argtypes=(wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD);fn.restype=wintypes.BOOL
        info=BasicInfo()
        if fn(msvcrt.get_osfhandle(stream.fileno()),0,ctypes.byref(info),ctypes.sizeof(info)) and info.change>0:
            return info.change
    except (OSError,ValueError,TypeError,AttributeError,ImportError):pass
    return None

def archive_identity(p):
    """Bind cached qualification to ordinary file replacement and metadata changes.

    On platforms/filesystems without a dependable change marker, read the exact
    digest instead. No archive is modified; the cache is not commercial approval.
    """
    def basic(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    before=p.lstat()
    if not stat.S_ISREG(before.st_mode) or p.is_symlink():raise ValueError('archive not regular')
    fingerprint=basic(before)
    if os.name!='nt' and before.st_ino and before.st_ctime_ns:
        return fingerprint+('posix',before.st_ctime_ns)
    with p.open('rb') as stream:
        opened=os.fstat(stream.fileno())
        if (opened.st_size,opened.st_mtime_ns)!=(before.st_size,before.st_mtime_ns):raise ValueError('archive identity changed')
        change=windows_change_time(stream) if os.name=='nt' and before.st_ino else None
        if change is not None:
            marker=('windows',change)
            if windows_change_time(stream)!=change:raise ValueError('archive change marker moved')
        else:
            marker=('digest',hashlib.file_digest(stream,'sha256').hexdigest())
        if (os.fstat(stream.fileno()).st_size,os.fstat(stream.fileno()).st_mtime_ns)!=(opened.st_size,opened.st_mtime_ns):raise ValueError('archive changed while reading')
    if basic(p.lstat())!=fingerprint:raise ValueError('archive identity changed')
    return fingerprint+marker

def quality(p):
    before=archive_identity(p)
    report=inspect(p)
    with zipfile.ZipFile(p) as z:
        privacy_gate(z)
        names=z.namelist()
        import ast, stat
        if len(names)!=len(set(n.casefold() for n in names)): raise ValueError("duplicate archive paths")
        if any(stat.S_ISLNK(i.external_attr>>16) for i in z.infolist()): raise ValueError("symlink in archive")
        for n in names:
            if n.endswith(".py"): ast.parse(z.read(n),filename=n)
        docs=any(Path(n).name.lower().startswith(("readme","guide","lire-moi","commencer-ici")) for n in names)
        launcher=any(Path(n).name.lower()=="start.bat" for n in names)
        report.update({"documentation":docs,"windows_launcher":launcher,"syntax_checked":True,"privacy_screen_passed":True,
                       "license_file_present":any(Path(n).name.lower().split(".")[0] in ("license","licence","copying") for n in names),
                       "archive_integrity_passed":True})
        if p.parent.name=="utilities" and {"app.py","example.csv","README.txt","START.bat"}.issubset(names):
            # Run only locally manufactured utility code matching the current approved generator.
            import build_utilities, tempfile, csv
            spec=build_utilities.PROGRAMS.get(p.stem.removesuffix("-DESKTOP-V1"))
            if spec:
                header,columns,fixture,expected,body=spec
                code=build_utilities.source(header,columns,body)
                if z.read("app.py")==code.encode("utf8") and z.read("example.csv")==(header+"\n"+fixture).encode("utf8"):
                    with tempfile.TemporaryDirectory(dir=STATE) as d:
                        root=Path(d)
                        (root/"app.py").write_bytes(z.read("app.py"))
                        (root/"example.csv").write_bytes(z.read("example.csv"))
                        start=time.perf_counter()
                        subprocess.run([sys.executable,"-I",str(root/"app.py"),str(root/"example.csv"),str(root/"result.csv")],cwd=root,check=True,timeout=20,capture_output=True)
                        with (root/"result.csv").open(encoding="utf8",newline="") as f:
                            if list(csv.reader(f))!=[columns.split(",")]+expected: raise ValueError("acceptance mismatch")
                        checks=["expected_output"]
                        # Independent negative and boundary checks on the exact archived code.
                        def run_case(src,dst):
                            return subprocess.run([sys.executable,"-I",str(root/"app.py"),str(src),str(dst)],cwd=root,timeout=20,capture_output=True)
                        result=root/"result.csv"
                        original=result.read_bytes()
                        if run_case(root/"example.csv",result).returncode==0 or result.read_bytes()!=original:
                            raise ValueError("existing output protection failed")
                        checks.append("existing_output_protected")
                        bad=root/"bad.csv";bad.write_text("invalid_header\n1\n",encoding="utf8")
                        if run_case(bad,root/"bad-result.csv").returncode==0 or (root/"bad-result.csv").exists():
                            raise ValueError("invalid input rejection failed")
                        checks.append("invalid_header_rejected")
                        empty=root/"empty.csv";empty.write_text(header+"\n",encoding="utf8")
                        run_case(empty,root/"empty-result.csv").check_returncode()
                        with (root/"empty-result.csv").open(encoding="utf8",newline="") as f:
                            if list(csv.reader(f))!=[columns.split(",")]:raise ValueError("empty input mismatch")
                        checks.append("empty_input")
                        original=(root/"example.csv").read_bytes()
                        if run_case(root/"example.csv",root/"example.csv").returncode==0 or (root/"example.csv").read_bytes()!=original:
                            raise ValueError("input protection failed")
                        checks.append("input_protected")
                        bom=root/"bom.csv";bom.write_text(header+"\n"+fixture,encoding="utf-8-sig")
                        run_case(bom,root/"bom-result.csv").check_returncode()
                        with (root/"bom-result.csv").open(encoding="utf8",newline="") as f:
                            if list(csv.reader(f))!=[columns.split(",")]+expected:raise ValueError("BOM input mismatch")
                        checks.append("utf8_bom")
                        report.update({"runtime_fixture_passed":True,"runtime_checks":checks,"runtime_ms":round((time.perf_counter()-start)*1000),"input_columns":header.split(","),"output_columns":columns.split(","),"status":"desktop_candidate_gui_review_required" if "desktop.py" in names else "functional_candidate_business_review_required"})
        if p.parent.name=="local-webapps" and p.stem.endswith("-WEBAPP-V1"):
            import build_apps,build_utilities
            sku=p.stem.removesuffix("-WEBAPP-V1")
            spec=build_utilities.PROGRAMS.get(sku)
            if spec:
                checks=build_apps.verify_webapp(p,sku,spec)
                report.update({"status":"webapp_candidate_browser_review_required","runtime_fixture_passed":True,
                               "runtime_checks":checks,"input_columns":spec[0].split(","),"output_columns":spec[1].split(",")})
        if p.parent.name=="local-webapps" and p.stem.endswith("-ANALYSIS-V1"):
            import build_apps,build_utilities
            from contextlib import closing
            sku=p.stem.removesuffix("-ANALYSIS-V1")
            spec=build_utilities.PROGRAMS.get(sku)
            if spec and (STATE/"titan-queue.db").is_file():
                with closing(sqlite3.connect(STATE/"titan-queue.db",timeout=30)) as queue_db:
                    contract=build_apps.analysis_contracts(queue_db).get(sku)
                if contract:
                    checks=build_apps.verify_webapp(p,sku,spec,contract)
                    report.update(status="analysis_app_candidate_browser_review_required",runtime_fixture_passed=True,
                                  runtime_checks=checks,input_columns=spec[0].split(","),output_columns=spec[1].split(","))
        if p.parent.name=="make-editions" and p.stem.endswith("-MAKE-V1"):
            import build_make,build_make_code
            from contextlib import closing
            base=p.stem.removesuffix("-MAKE-V1")
            if (STATE/"titan-queue.db").is_file():
                with closing(sqlite3.connect(STATE/"titan-queue.db",timeout=30)) as queue_db:
                    contract=build_make.approved_rules(queue_db).get(base) or build_make_code.approved_contracts(queue_db).get(base)
                if contract:
                    if contract.get('kind')=='curated':
                        digest=build_make_code.base_proof(STATE,base,contract)
                        if digest is None:raise ValueError('Make code base proof unavailable')
                        checks=build_make_code.verify_code_edition(p,base,contract,digest)
                    else:checks=build_make.verify_rule_edition(p,base,contract)
                    report.update(status="make_candidate_import_review_required",runtime_checks=checks,make_import_verified=False)
        if p.parent.name in ("standalone-apps","standalone-sites"):
            import format_registry as formats
            from contextlib import closing
            format_module=formats.module_for_sku(p.stem)
            if format_module is not None and p.parent.name==format_module.DIRECTORY and (STATE/"titan-queue.db").is_file():
                database=(STATE/"titan-queue.db").resolve()
                if database!=(STATE/"titan-queue.db").absolute():raise ValueError("unsafe standalone database")
                with closing(sqlite3.connect(database.as_uri()+"?mode=ro",uri=True,timeout=30)) as queue_db:
                    admitted=format_module.verified_identity(queue_db)
                    proven=any(json.loads(raw)==format_module.task_spec() for (raw,) in queue_db.execute("SELECT spec FROM titan_tasks WHERE state='built' AND artifact_sha256=?",(report["sha256"],)))
                if admitted and proven and shutil.which("node"):
                    proof=format_module.verify(p)
                    app=format_module.GENERATOR=="standalone_app"
                    report.update(status="webapp_candidate_browser_review_required" if app else "site_candidate_browser_review_required",runtime_fixture_passed=False,
                                  runtime_checks=format_module.CHECKS if format_module.KIND in formats.SOURCE_ONLY_KINDS else ["exact_archive","local_csp","static_control_labels","independent_state_machine" if app else "independent_arithmetic_and_configuration","portable_backup_validation" if app else "unsubmitted_request_validation"],standalone_contract_verified=True,browser_ui_passed=False)
                elif admitted and proven:report.update(status="site_candidate_node_runtime_required")
        if p.parent.name=="static-sites" and p.stem.endswith("-SITE-V1"):
            import build_web
            from contextlib import closing
            base=p.stem.removesuffix("-SITE-V1")
            if (STATE/"titan-queue.db").is_file():
                with closing(sqlite3.connect(STATE/"titan-queue.db",timeout=30)) as queue_db:
                    contract=build_web.approved_sites(queue_db).get(base)
                if contract:
                    if shutil.which("node"):
                        checks=build_web.verify_site(p,base,contract)
                        report.update(status="site_candidate_browser_review_required",runtime_checks=checks)
                    else:report.update(status="site_candidate_node_runtime_required")
    if before!=archive_identity(p): raise ValueError("archive changed during qualification")
    return report
class CatalogCapacityError(RuntimeError):
    """The legacy single-file public feed cannot grow without bound."""
CATALOG_CONTENT_MAX_BYTES=900_000

def merge_public_feed(old, export):
    from profession_next_workflows import exact_metadata,enrich
    metadata=exact_metadata()
    merged={p["sku"]:p for p in old.get("products",[])}
    if len(merged)!=len(old.get("products",[])): raise ValueError("duplicate existing SKU")
    conflicts=[]
    added=0
    for p in export["products"]:
        if p["sku"] in merged:
            existing=merged[p["sku"]]
            if existing.get("sha256")!=p.get("sha256"): conflicts.append(p["sku"])
            elif (existing.get("payment_enabled") is False and p.get("payment_enabled") is False
                  and existing.get("status")==p.get("status")=="fixture_tested"
                  and p["sku"].startswith("FLUX-PY-INNOV-")
                  and existing.get("title","")==p["sku"].removeprefix("FLUX-PY-").replace("-"," ").title()
                  and isinstance(p.get("title"),str) and p["title"].strip()):
                # Replace only the old hash placeholder; retain every other field.
                merged[p["sku"]]={**existing,"title":p["title"]}
            if (existing.get("sha256")==p.get("sha256") and existing.get("payment_enabled") is False
                and p.get("payment_enabled") is False and existing.get("status")==p.get("status")=="fixture_tested"
                and isinstance(p.get("occupation_codes"),list) and p["occupation_codes"]):
                import re
                codes=p["occupation_codes"]
                old_codes=existing.get("occupation_codes",[])
                if isinstance(old_codes,list) and all(isinstance(code,str) and re.fullmatch(r"[A-Z][0-9]{4}",code) for code in codes+old_codes):
                    merged[p["sku"]]={**merged[p["sku"]],"occupation_codes":sorted(set(codes+old_codes))}
            if existing.get("sha256")==p.get("sha256"):
                merged[p["sku"]]=enrich(merged[p["sku"]],metadata)
        else:
            merged[p["sku"]]=enrich(p,metadata)
            added+=1
    from catalog_partition import public_product
    # The verified local export retains the evidence. Only customer metadata
    # crosses this boundary, including when re-reading an older remote feed.
    feed={"schema":1,"products":sorted((public_product(p) for p in merged.values()),key=lambda p:p["sku"])}
    result={"remote_count":len(merged),"added_metadata":added,"version_conflicts":sorted(set(conflicts))}
    return feed,result

def _publish_legacy_catalog(export):
    """Additive authenticated GitHub publication; no secrets in repository or logs."""
    import urllib.request, urllib.error, base64
    token=os.environ.get("FLUX_CATALOG_TOKEN")
    if not token:
        raise RuntimeError("catalog token missing")
    url="https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/contents/flux/marketplace/public-catalog.json"
    headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","User-Agent":"LEVIF-FLUX-TITAN"}
    for attempt in range(3):
        old={};sha=None
        try:
            with urllib.request.urlopen(urllib.request.Request(url+"?ref=main",headers=headers),timeout=30) as response:
                data=json.load(response)
            sha=data["sha"]
            if data.get("size",0)>CATALOG_CONTENT_MAX_BYTES or not data.get("content"):
                raise CatalogCapacityError("legacy public feed requires partitioned migration")
            old_bytes=base64.b64decode(data["content"])
            if len(old_bytes)>CATALOG_CONTENT_MAX_BYTES:
                raise CatalogCapacityError("legacy public feed requires partitioned migration")
            old=json.loads(old_bytes)
            if old.get("schema")!=1 or not isinstance(old.get("products"),list): raise ValueError("unexpected existing feed")
        except urllib.error.HTTPError as e:
            if e.code!=404: raise
        feed,result=merge_public_feed(old,export)
        result['attempts']=attempt+1
        if feed==old or not feed["products"]:
            return result
        feed_bytes=json.dumps(feed,ensure_ascii=False,indent=2).encode("utf8")
        if len(feed_bytes)>CATALOG_CONTENT_MAX_BYTES:
            raise CatalogCapacityError("legacy public feed requires partitioned migration")
        payload={"message":"FLUX: publish verified production metadata","branch":"main","content":base64.b64encode(feed_bytes).decode("ascii")}
        if sha: payload["sha"]=sha
        request=urllib.request.Request(url,data=json.dumps(payload).encode("utf8"),headers={**headers,"Content-Type":"application/json"},method="PUT")
        try:
            with urllib.request.urlopen(request,timeout=30) as response: json.load(response)
            return result
        except urllib.error.HTTPError as e:
            if e.code!=409 or attempt==2: raise
            time.sleep(attempt+1)
    raise RuntimeError("catalog retry exhausted")

def publish_catalog(export):
    """Use legacy until its safe capacity; thereafter resume atomic partitions."""
    import catalog_partition
    remote=catalog_partition.Github(os.environ.get("FLUX_CATALOG_TOKEN"))
    manifest=remote.read(catalog_partition.MANIFEST,"main",optional=True)
    if manifest is None:
        try:return _publish_legacy_catalog(export)
        except CatalogCapacityError:pass
    return catalog_partition.publish_partitioned(remote,export,merge_public_feed,
        checkpoint=STATE/"catalog-publication-checkpoint.json")

def cycle(publish=True):
    from contextlib import closing
    STATE.mkdir(parents=True,exist_ok=True)
    innovation_titles={}
    innovation_occupations={}
    standalone_active=set()
    import format_registry as formats
    if (STATE/'titan-queue.db').is_file():
        import titan_innovation,build_utilities
        with closing(sqlite3.connect(STATE/'titan-queue.db',timeout=30)) as queue_db:
            titan_innovation.load_approved(queue_db,build_utilities.PROGRAMS)
            innovation_titles=titan_innovation.public_titles(queue_db)
            import titan_discovery
            innovation_occupations=titan_discovery.public_specific_occupations(queue_db)
            standalone_active={m.SKU for m in formats.MODULES.values() if m.verified_identity(queue_db)}
    with closing(sqlite3.connect(STATE/"factory.db")) as db:
        db.execute("create table if not exists inventory(path text primary key, report text, updated real)")
        paths=discover()+sorted((STATE/"output").rglob("*.zip"))
        db.execute("create table if not exists quality_cache (path text primary key, size integer, mtime_ns integer, policy text, identity text)")
        if 'identity' not in {row[1] for row in db.execute('pragma table_info(quality_cache)')}:
            db.execute('alter table quality_cache add column identity text')
        policy=hashlib.sha256(Path(__file__).read_bytes()+Path(__file__).with_name("build_utilities.py").read_bytes()+Path(__file__).with_name("build_apps.py").read_bytes()+Path(__file__).with_name("build_make.py").read_bytes()+Path(__file__).with_name("build_web.py").read_bytes()+str(shutil.which("node") or "").encode("utf8")).hexdigest()
        cached={p:(size,mtime,version,identity) for p,size,mtime,version,identity in db.execute("select path,size,mtime_ns,policy,identity from quality_cache")}
        past={p:(json.loads(r),updated) for p,r,updated in db.execute("select path,report,updated from inventory")}
        valid={p for p,(r,updated) in past.items() if r.get("status")!="rejected" and time.time()-updated<7*86400}
        pending={}
        current={}
        paths=list(dict.fromkeys(paths))
        # Include admission state in cache identity per innovation archive, not
        # globally. A stale certificate invalidates the old positive report.
        import build_utilities
        def archive_policy(p):
            stem=p.stem
            format_module=formats.module_for_sku(stem)
            if format_module is not None:
                return policy+":"+format_module.version()+(":active" if stem in standalone_active else ":inactive")
            if stem.startswith("FLUX-PY-INNOV-"):
                base=stem
                for suffix in ("-DESKTOP-V1","-WEBAPP-V1","-ANALYSIS-V1","-SITE-V1","-MAKE-V1"):
                    base=base.removesuffix(suffix)
                return policy+(":active" if base in build_utilities.PROGRAMS else ":inactive")
            return policy
        for p in paths:
            try:
                identity=archive_identity(p)
                signature=(identity[2],identity[3],archive_policy(p),json.dumps(identity,separators=(',',':')))
                if str(p) not in valid or cached.get(str(p))!=signature:
                    pending[p]=signature
                else:
                    current[str(p)]=past[str(p)][0]
            except (OSError,ValueError,TypeError,RuntimeError) as exc:
                # Never reuse an earlier positive report when this archive is unreadable.
                report={'status':'rejected','error':type(exc).__name__}
                db.execute("delete from quality_cache where path=?",(str(p),))
                db.execute("insert or replace into inventory values(?,?,?)",(str(p),json.dumps(report),time.time()))
                current[str(p)]=report
        # A revision/policy change can invalidate the entire historic stock.
        # Admit only a short adaptive wave at a time; don't schedule hundreds
        # of ZIP checks before learning about pause or resource pressure.
        # Unseen newly generated products get 3 of 4 slots when both queues
        # have work. The fourth remains available even with batch=1.
        from collections import deque
        new=deque(sorted((p for p in pending if str(p) not in past and p.is_relative_to(STATE/"output")),
                         key=lambda p:(pending[p][1],str(p))))
        new_set=set(new)
        history=deque(sorted((p for p in pending if p not in new_set),
                              key=lambda p:(past.get(str(p),({},0))[1],str(p))))
        db.execute("create table if not exists quality_cursor(slot integer primary key, next_turn integer not null)")
        turn_row=db.execute("select next_turn from quality_cursor where slot=1").fetchone()
        turn=int(turn_row[0])%4 if turn_row else 0
        attempts=0
        successful=0
        stop_reason="completed"
        cycle_budget=None
        while new or history:
            settings=control_api.load(STATE)
            if not control_api.enabled(settings,"inventory_and_publication"):
                stop_reason="operator_pause";break
            try:
                pressure=control_api.stage_pressure(STATE)
                if pressure:
                    stop_reason=pressure;break
                # The inventory module is independently switchable. Reuse
                # the shared resource budget without treating a disabled
                # design engine as a pause of this explicitly enabled stage.
                effective={**settings,"modules":{**settings["modules"],"design_and_build":True}}
                decision=control_api.adaptive_budget(effective,control_api.resource_snapshot(STATE))
            except (OSError,ValueError,TypeError):
                stop_reason="resource_measurement_unavailable";break
            limits=decision["limits"]
            if cycle_budget is None:cycle_budget=limits["batch"]
            remaining=min(cycle_budget,limits["batch"])-attempts
            if remaining<=0:
                stop_reason="resource_budget" if not limits["batch"] else "batch_budget"
                break
            wave=[]
            for _ in range(min(limits["workers"],remaining)):
                if new and history:
                    chosen=history if turn==3 else new
                    turn=(turn+1)%4
                elif new: chosen=new
                elif history: chosen=history
                else:break
                wave.append(chosen.popleft())
            # Exactly this wave is submitted. The next wave needs a fresh
            # pause/pressure check; no process is killed mid-qualification.
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(wave)) as pool:
                jobs={pool.submit(quality,p):p for p in wave}
                for job in concurrent.futures.as_completed(jobs):
                    p=jobs[job]
                    try:
                        report=job.result()
                        identity=archive_identity(p)
                        if (identity[2],identity[3],archive_policy(p),json.dumps(identity,separators=(',',':')))!=pending[p]:
                            raise ValueError("archive changed during verification")
                        db.execute("insert or replace into quality_cache(path,size,mtime_ns,policy,identity) values(?,?,?,?,?)",(str(p),*pending[p]))
                        if report.get("status")!="rejected":successful+=1
                    except Exception as e:
                        report={"status":"rejected","error":str(e)}
                        db.execute("delete from quality_cache where path=?",(str(p),))
                    db.execute("insert or replace into inventory values(?,?,?)",(str(p),json.dumps(report),time.time()))
                    current[str(p)]=report
                    attempts+=1
            db.execute("insert or replace into quality_cursor values(1,?)",(turn,))
            db.commit()
        db.commit()
        # Deferred paths keep their historical DB record but cannot contribute
        # an old positive result to current proof, staging, or publication.
        waiting=list(new)+list(history)
        blocked_skus={p.stem for p in waiting}
        qualification={"archive_paths_discovered":len(paths),"attempted":attempts,"successful":successful,"pending_new":len(new),
                       "pending_review":len(history),"stop_reason":stop_reason,
                       "budget":cycle_budget,"blocked_skus":len(blocked_skus)}
        rows=[(p,json.dumps(r)) for p,r in current.items() if Path(p).is_file() and Path(p).stem not in blocked_skus]
        rows.extend((str(p),json.dumps({"status":"qualification_deferred"})) for p in waiting)
    result={"discovered":len(paths),"qualification":qualification,"inventory":[{"path":p,**json.loads(r)} for p,r in rows],"functional_candidates":sum(json.loads(r).get("runtime_fixture_passed",False) for p,r in rows),"commercially_qualified":0}
    tmp=STATE/"report.tmp";tmp.write_text(json.dumps(result,indent=2),encoding="utf8");tmp.replace(STATE/"report.json")
    registry={}
    for entry in result["inventory"]:
        digest=entry.get("sha256")
        if not digest: continue
        sku=Path(entry["path"]).stem
        try: archive_bytes=Path(entry["path"]).stat().st_size
        except OSError: continue
        record=registry.setdefault(sku,{"sku":sku,"brand":"LEVIF FLUX","variants":{},"sale_enabled":False})
        record["variants"][digest]={"sha256":digest,"status":entry["status"],"runtime_fixture_passed":entry.get("runtime_fixture_passed",False),"documentation":entry.get("documentation",False),"bytes":archive_bytes,
            "technical_evidence":{k:entry[k] for k in ("archive_integrity_passed","syntax_checked","privacy_screen_passed","windows_launcher","license_file_present","runtime_checks","runtime_ms","input_columns","output_columns") if k in entry}}
    for record in registry.values():
        variants=list(record["variants"].values())
        record["status"]="version_conflict" if len(variants)>1 else variants[0]["status"]
        record["variants"]=variants
    catalog={"schema":1,"generated_at":time.time(),"unique_skus":len(registry),"unique_archives":len({v["sha256"] for r in registry.values() for v in r["variants"]}),"commercially_qualified":0,"products":sorted(registry.values(),key=lambda r:r["sku"])}
    tmp=STATE/"catalog-candidates.tmp"
    tmp.write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(STATE/"catalog-candidates.json")
    # Private qualification work queue; no automatic approval of human reviews.
    queue=[]
    for record in catalog["products"]:
        status=record["status"]
        checks=[]
        if status=="version_conflict": checks.append("resolve_immutable_version_conflict")
        if status=="functional_candidate_business_review_required":
            checks.extend(["business_review","privacy_review","license_review","documentation_review","private_delivery_test"])
        elif status=="desktop_candidate_gui_review_required":
            checks.extend(["windows_gui_test","business_review","privacy_review","license_review","documentation_review","private_delivery_test"])
        elif status=="site_candidate_browser_review_required":
            checks.extend(["browser_ui_test","business_review","privacy_review","license_review","documentation_review","private_delivery_test"])
        elif status=="make_candidate_import_review_required":
            checks.extend(["make_import_test","make_execution_test","business_review","privacy_review","license_review","documentation_review","private_delivery_test"])
        elif status in ("webapp_candidate_browser_review_required","analysis_app_candidate_browser_review_required"):
            checks.extend(["browser_ui_test","business_review","privacy_review","license_review","documentation_review","private_delivery_test"])
        elif status!="version_conflict":
            checks.extend(["functional_runtime_test","business_review","privacy_review","license_review","documentation_review","private_delivery_test"])
        queue.append({"sku":record["sku"],"status":status,"archive_digests":[v["sha256"] for v in record["variants"]],"pending_checks":checks,"sale_enabled":False,
            "review_priority":"business_review" if status=="functional_candidate_business_review_required" else "gui_review" if status=="desktop_candidate_gui_review_required" else "technical_review",
            "evidence":[{"sha256":v["sha256"],"bytes":v["bytes"],"documentation_present":v["documentation"],"runtime_fixture_passed":v["runtime_fixture_passed"],**v["technical_evidence"]} for v in record["variants"]]})
    priority={"business_review":0,"gui_review":1,"technical_review":2}
    queue.sort(key=lambda item:(priority[item["review_priority"]],item["sku"]))
    from collections import Counter
    control_api.atomic_json(STATE/"qualification-queue.json",{"schema":1,"generated_at":time.time(),"counts":dict(Counter(x["review_priority"] for x in queue)),"items":queue,"payment_activation":False})
    # This is local technical evidence, never a signed commercial approval.
    print(json.dumps({"qualification_queue":len(queue),"ready_for_business_review":sum(x["status"]=="functional_candidate_business_review_required" for x in queue)}),flush=True)
    # Public metadata only; never export local paths or private runtime data.
    import re
    public=[]
    for record in catalog["products"]:
        sku=record["sku"]
        if not re.fullmatch(r"FLUX-[A-Z0-9-]{1,180}",sku): continue
        families={"functional_candidate_business_review_required":"Python","desktop_candidate_gui_review_required":"Application","webapp_candidate_browser_review_required":"Application","analysis_app_candidate_browser_review_required":"Application","make_candidate_import_review_required":"Make","site_candidate_browser_review_required":"Web"}
        family=families.get(record["status"])
        if not family:continue
        public.append({"sku":sku,"title":innovation_titles.get(sku,sku.removeprefix("FLUX-PY-").removesuffix("-001").replace("-"," ").title()),"brand":"LEVIF FLUX","family":family,"status":"fixture_tested" if family=="Python" else "technical_candidate","payment_enabled":False,"sha256":record["variants"][0]["sha256"]})
        format_module=formats.module_for_sku(sku)
        if (family=="Python" or format_module is not None) and sku in innovation_occupations:public[-1]["occupation_codes"]=innovation_occupations[sku]
        if format_module is not None:
            public[-1]["title"]=format_module.TITLE
            public[-1]["description"]=format_module.DESCRIPTION
        if family=="Python" and sku in innovation_titles:
            import titan_typed_ratio
            if innovation_titles[sku]==titan_typed_ratio.TITLE:public[-1]["description"]=titan_typed_ratio.DESCRIPTION
        if family=="Make" and "exact_scenario_design" in record['variants'][0].get('technical_evidence',{}).get('runtime_checks',[]):
            base=sku.removesuffix('-MAKE-V1')
            if base in innovation_titles:public[-1]['title']=innovation_titles[base]+' — Make'
            if base in innovation_occupations:public[-1]['occupation_codes']=innovation_occupations[base]
            public[-1]['description']='Édition Make du calcul métier FLUX. Le moteur et ses exemples sont vérifiés hors ligne ; import et exécution dans Make restent à valider. Aucun envoi ni connexion externe préconfigurés.'
    try:
        import heritage_publication
        public=heritage_publication.attach(public,heritage_publication.collect(STATE,ROOT))
        import legacy_titan_qualification
        public=legacy_titan_qualification.attach_revisions(public,STATE)
    except (OSError,ValueError,TypeError,AttributeError):pass
    from profession_next_workflows import exact_metadata,enrich
    metadata=exact_metadata()
    public=[enrich(p,metadata) for p in public if p["sku"] not in blocked_skus]
    export={"schema":1,"products":public}
    tmp=STATE/"public-catalog.tmp"
    tmp.write_text(json.dumps(export,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(STATE/"public-catalog.json")
    publication={"updated_at":time.time(),"eligible_metadata":len(public),"payment_enabled":False,"qualification_pending":len(waiting)}
    if not publish or not control_api.enabled(control_api.load(STATE),"publication"):
        publication["status"]="paused"
    elif not os.environ.get("FLUX_CATALOG_TOKEN"):
        publication["status"]="awaiting_catalog_token"
    else:
        try:
            publication.update(publish_catalog(export))
            publication["status"]="version_conflicts" if publication["version_conflicts"] else "partition_batch_pending" if publication.get("pending_partitions") else "synchronized"
        except Exception as e:
            publication.update(status="deferred",error=type(e).__name__)
            if isinstance(getattr(e,"code",None),int):publication["http_code"]=e.code
            print("Catalog publication deferred: "+type(e).__name__,flush=True)
    control_api.atomic_json(STATE/"publication-status.json",publication)
    # One independent product-level acceptance pass, never a parallel factory.
    try:
        import pilot_qualification
        if not waiting and stop_reason=="completed" and not control_api.stage_pressure(STATE):
            pilot_qualification.qualify_one_product(STATE,control_api.load(STATE))
    except Exception as exc:
        print(json.dumps({"product_qualification":"deferred","error":type(exc).__name__}),flush=True)



    with closing(sqlite3.connect(STATE/"factory.db")) as db:
        tables={r[0] for r in db.execute("select name from sqlite_master where type='table'")}
        jobs=[{"family":f,"fingerprint":fp,"status":st,"detail":json.loads(d)} for f,fp,st,d in db.execute("select family,fingerprint,status,detail from production_jobs")] if "production_jobs" in tables else []
    from collections import Counter
    metrics={"timestamp":time.time(),"qualification":qualification,"unique_skus":catalog["unique_skus"],"unique_archives":catalog["unique_archives"],"status_counts":dict(Counter(r["status"] for r in catalog["products"])),"functional_candidates":sum(r["status"]=="functional_candidate_business_review_required" for r in catalog["products"]),"webapp_editions":sum(r["status"]=="webapp_candidate_browser_review_required" and r["sku"] not in formats.SKUS for r in catalog["products"]),"standalone_app_candidates":sum(r["status"]=="webapp_candidate_browser_review_required" and r["sku"] in formats.SKUS for r in catalog["products"]),"analysis_apps":sum(r["status"]=="analysis_app_candidate_browser_review_required" for r in catalog["products"]),"make_editions":sum(r["status"]=="make_candidate_import_review_required" for r in catalog["products"]),"static_sites":sum(r["status"]=="site_candidate_browser_review_required" and r["sku"] not in formats.SKUS for r in catalog["products"]),"standalone_site_candidates":sum(r["status"]=="site_candidate_browser_review_required" and r["sku"] in formats.SKUS for r in catalog["products"]),"commercially_qualified":0,"disk_free_bytes":shutil.disk_usage(STATE).free,"jobs":jobs}
    tmp=STATE/"metrics.tmp"
    tmp.write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(STATE/"metrics.json")
    print(json.dumps({k:v for k,v in metrics.items() if k!="jobs"},ensure_ascii=False),flush=True)
def manufacture():
    import build_python, build_web, build_make, build_apps
    STATE.mkdir(parents=True,exist_ok=True)
    results={}
    for name,builder in (("python",build_python.build),("web",build_web.build),("make",build_make.build),("apps",build_apps.build)):
        try:
            results[name]={"status":"completed","result":builder(STATE/"output"/name)}
        except Exception as e:
            results[name]={"status":"failed","error":str(e)}
    tmp=STATE/"production.tmp"
    tmp.write_text(json.dumps(results,indent=2),encoding="utf8")
    tmp.replace(STATE/"production.json")
    print(json.dumps(results,indent=2),flush=True)
def progressive(settings=None):
    """Run changed builder inputs once; stage output before additive promotion."""
    import tempfile, shutil
    STATE.mkdir(parents=True,exist_ok=True)
    settings=settings or control_api.load(STATE)
    sources={
        "utilities": [Path(__file__).with_name("build_utilities.py")],
        "python": [ROOT/"flux/industrial/python", Path(__file__).with_name("build_python.py")],
        "web": [ROOT/"flux/web-library", Path(__file__).with_name("build_web.py")],
        "make": [ROOT/"flux", Path(__file__).with_name("build_make.py")],
        "apps": [Path(__file__).with_name("apps_205_240.py"),Path(__file__).with_name("build_apps.py")],
    }
    import shutil
    # The V180/V181 factory file is unchanged between those revisions.
    # The only V182 changes here concern scheduling, not archive contents.
    # Reuse an exact completed historical fingerprint when local Git has
    # that verified blob; otherwise keep the normal additive rebuild.
    prefixes=[Path(__file__).read_bytes()]
    if os.name=="nt" and os.environ.get("GITHUB_ACTIONS")!="true" and (ROOT/".git").exists():
        expected="935615a186a0dcddabd582a51bb50a2ab39d61ea"
        try:
            old=subprocess.run(["git","cat-file","blob",expected],cwd=ROOT,
                env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0",GCM_INTERACTIVE="Never"),
                capture_output=True,check=True,timeout=5).stdout
            if isinstance(old,bytes) and hashlib.sha1(f"blob {len(old)}\0".encode()+old).hexdigest()==expected:
                prefixes.extend((old,old.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n")))
        except (OSError,subprocess.SubprocessError):pass
    def fingerprint(family,roots):
        hashes=[hashlib.sha256(prefix) for prefix in prefixes]
        for root in roots:
            files=[root] if root.is_file() else sorted(root.rglob("*"))
            for p in files:
                if not p.is_file() or p.suffix.lower() not in (".py",".json",".html",".css",".js"): continue
                if family=="make" and p!=roots[-1] and "blueprint" not in p.name.lower(): continue
                name=str(p.relative_to(ROOT)).encode("utf8")
                digest=hashlib.sha256(p.read_bytes()).digest()
                for h in hashes:
                    h.update(name);h.update(digest)
        return [h.hexdigest() for h in hashes]
    def execute(family):
        with tempfile.TemporaryDirectory(dir=STATE) as d:
            stage=Path(d)
            script="import importlib,sys,json; from pathlib import Path; print(json.dumps(importlib.import_module('build_'+sys.argv[1]).build(Path(sys.argv[2]),**({'include_legacy_editions':False} if sys.argv[1]=='utilities' else {}))))"
            proc=subprocess.run([sys.executable,"-c",script,family,str(stage)],cwd=Path(__file__).parent,capture_output=True,text=True,encoding="utf8",errors="replace",timeout=900,check=True)
            result=json.loads(proc.stdout.strip().splitlines()[-1])
            archives=sorted(stage.rglob("*.zip"))
            rejected=[]
            approved=[]
            for p in archives:
                try:
                    inspect(p)
                    with zipfile.ZipFile(p) as z: privacy_gate(z)
                    approved.append(p)
                except (ValueError,OSError,zipfile.BadZipFile) as e:
                    rejected.append({"sku":p.stem,"reason":type(e).__name__})
            added=0
            for p in approved:
                dest=STATE/"output"/family/p.relative_to(stage)
                dest.parent.mkdir(parents=True,exist_ok=True)
                if dest.exists():
                    if hashlib.sha256(dest.read_bytes()).digest()!=hashlib.sha256(p.read_bytes()).digest():
                        print(json.dumps({"family":family,"sku":dest.stem,"event":"existing_archive_preserved"}),flush=True)
                    continue
                tmp=dest.with_suffix(".pending")
                shutil.copyfile(p,tmp)
                tmp.replace(dest)
                added+=1
            return {"result":result,"archives":len(archives),"added":added,"approved":len(approved),"rejected":rejected}
    from contextlib import closing
    with closing(sqlite3.connect(STATE/"factory.db",timeout=30)) as db, db:
        db.execute("create table if not exists production_jobs (family text, fingerprint text, status text, detail text, primary key(family,fingerprint))")
        db.execute("create table if not exists retry_state (family text, fingerprint text, attempts integer, next_retry real, primary key(family,fingerprint))")
        jobs={}
        fingerprint_errors={}
        for family,roots in sources.items():
            if not control_api.enabled(settings,family):continue
            try: fp,*previous_fps=fingerprint(family,roots)
            except OSError as e:
                fingerprint_errors[family]=type(e).__name__
                print(json.dumps({"family":family,"status":"failed","error":type(e).__name__}),flush=True);continue
            if db.execute("select 1 from production_jobs where family=? and fingerprint=? and status='completed'",(family,fp)).fetchone(): continue
            previous=next((row for old in previous_fps if (row:=db.execute(
                "select detail from production_jobs where family=? and fingerprint=? and status='completed'",(family,old)).fetchone())),None)
            if previous is not None:
                db.execute("insert or ignore into production_jobs values(?,?,?,?)",(family,fp,"completed",previous[0]))
                continue
            retry=db.execute("select attempts,next_retry from retry_state where family=? and fingerprint=?",(family,fp)).fetchone()
            if retry and retry[1]>time.time(): continue
            jobs[family]=(fp,retry[0] if retry else 0)
        if shutil.disk_usage(STATE).free<2*1024**3:
            print("Production paused: less than 2 GiB free",flush=True);return
        deferred=set()
        if os.name=="nt" and os.environ.get("GITHUB_ACTIONS")!="true":
            current=control_api.load(STATE)
            if current["paused"] or control_api.stage_pressure(STATE):return {}
            deferred=set(list(jobs)[1:])
            jobs=dict(list(jobs.items())[:1])
        with concurrent.futures.ThreadPoolExecutor(max_workers=1 if os.name=="nt" else min(settings['workers'],max(1,(os.cpu_count() or 2)//2))) as pool:
            family_report={f:{"status":"scheduled" if f in jobs else ("paused" if f in deferred or not control_api.enabled(settings,f) else "no_new_job")} for f in sources}
            for family,error in fingerprint_errors.items():
                family_report[family]={"status":"failed","error":error,"added":0}
            control_api.atomic_json(STATE/"family-status.json",{"updated_at":time.time(),"pid":os.getpid(),"families":family_report})
            pending={pool.submit(execute,f):f for f in jobs}
            for future in concurrent.futures.as_completed(pending):
                family=pending[future];fp,attempts=jobs[family]
                try:
                    detail=future.result();status="completed"
                    db.execute("delete from retry_state where family=? and fingerprint=?",(family,fp))
                except Exception as e:
                    status="failed";detail={"error":type(e).__name__}
                    if isinstance(e,subprocess.CalledProcessError):
                        import re
                        detail["exit_code"]=e.returncode
                        diagnostic=e.stderr or ""
                        if isinstance(diagnostic,bytes): diagnostic=diagnostic.decode("utf8",errors="replace")
                        # Keep only exception categories, never paths, source lines or credentials.
                        detail["exception_types"]=sorted(set(re.findall(r"(?m)^([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)):",diagnostic)))
                    elif isinstance(e,subprocess.TimeoutExpired): detail["timeout_seconds"]=e.timeout
                    db.execute("insert or replace into retry_state values(?,?,?,?)",(family,fp,attempts+1,time.time()+min(3600,300*2**min(attempts,4))))
                db.execute("insert or replace into production_jobs values(?,?,?,?)",(family,fp,status,json.dumps(detail)))
                db.commit()
                family_report[family]={"status":status,"added":detail.get("added",0),"error":detail.get("error")}
                control_api.atomic_json(STATE/"family-status.json",{"updated_at":time.time(),"pid":os.getpid(),"families":family_report})
                print(json.dumps({"family":family,"status":status,"added":detail.get("added",0),"archives":detail.get("archives",0),"error":detail.get("error")}),flush=True)
        return family_report
def commerce_audit_fingerprint(root):
    """Fingerprint all Python and Node commerce sources plus their runtime and fixture."""
    root=Path(root).resolve()
    h=hashlib.sha256(b"FLUX-commerce-offline-v2")
    paths=set()
    for directory,patterns in ((root,("*.py","*.sql","*.js","*.mjs","*.html")),
                               (root/"vercel",("*.mjs","*.js","*.sql","*.json"))):
        for pattern in patterns:paths.update(directory.glob(pattern))
    for p in sorted(paths,key=lambda p:p.relative_to(root).as_posix()):
        if p.resolve()!=p or not p.is_file():raise ValueError("unsafe commerce source")
        label=p.relative_to(root).as_posix().encode("utf8")
        h.update(len(label).to_bytes(4,"big"));h.update(label)
        h.update(hashlib.sha256(p.read_bytes()).digest())
    fixture=root.parent/"telechargements"/"packs"/"FLUX-HORIZON-STOCK-V1.zip"
    if fixture.is_file():
        if fixture.resolve()!=fixture:raise ValueError("unsafe commerce fixture")
        with fixture.open("rb") as f:h.update(hashlib.file_digest(f,"sha256").digest())
    else:h.update(b"offline-fixture-missing")
    node=shutil.which("node")
    h.update(sys.version.encode("utf8"))
    if node:
        runtime=Path(node).resolve()
        st=runtime.stat()
        h.update(str(runtime).encode("utf8"))
        h.update(str((st.st_size,st.st_mtime_ns)).encode("ascii"))
    else:h.update(b"node-unavailable")
    return h.hexdigest()

def commerce_audit():
    """Run offline Python and Node commerce checks once per exact source/runtime revision."""
    root=ROOT/"flux"/"marketplace"
    script=root/"audit_commerce.py"
    if not script.is_file():return
    report=STATE/"commerce-audit.json"
    stamp=STATE/"commerce-audit.sha256"
    try:
        fingerprint=commerce_audit_fingerprint(root)
        def current_report():
            try:
                if report.stat().st_size>1_000_000:return {}
                data=json.loads(report.read_text(encoding="utf8"))
                return data if isinstance(data,dict) and data.get("source_fingerprint")==fingerprint else {}
            except (OSError,ValueError,TypeError):return {}
        def passed(data):
            integer_counts=("tests_run","node_tests_run","node_tests_passed","node_tests_skipped","node_database_tests_not_run")
            if any(type(data.get(k)) is not int or data[k]<0 for k in integer_counts):return False
            return (data.get("offline_tests_passed") is True and data.get("offline_python_tests_passed") is True
                and data.get("offline_node_tests_passed") is True and data.get("commercial_activation") is False
                and data.get("live_checkout_verified") is False and data.get("live_delivery_verified") is False
                and data.get("node_status")=="passed" and data["tests_run"]>0 and data["node_tests_passed"]>0
                and data["node_tests_run"]==data["node_tests_passed"]+data["node_tests_skipped"]
                and data["node_tests_skipped"]==data["node_database_tests_not_run"]
                and all(data.get(k)==[] for k in ("failures","errors","skipped")))
        cached=current_report()
        if passed(cached) and stamp.is_file() and stamp.read_text(encoding="utf8")==fingerprint:return
        STATE.mkdir(parents=True,exist_ok=True)
        private_temp,_=control_api.private_staging_root(STATE,ROOT)
        proc=subprocess.run([sys.executable,str(script),"--report",str(report),
            "--fingerprint",fingerprint,"--private-temp",str(private_temp)],cwd=root,capture_output=True,timeout=180)
        data=current_report()
        ok=proc.returncode==0 and passed(data) and commerce_audit_fingerprint(root)==fingerprint
        if ok:stamp.write_text(fingerprint,encoding="utf8")
        summary={"commerce_audit":"passed" if ok else "failed","exit_code":proc.returncode}
        for key in ("tests_run","failures","errors","skipped","offline_tests_passed","offline_python_tests_passed",
                    "offline_node_tests_passed","node_status","node_tests_run","node_tests_passed",
                    "node_tests_skipped","node_database_tests_not_run","node_external_suites_not_run"):
            if isinstance(data.get(key),(int,bool)):summary[key]=data[key]
            elif isinstance(data.get(key),list):summary[key+"_count"]=len(data[key])
            elif key=="node_status" and data.get(key) in ("passed","failed","unavailable","suite_incomplete","invalid_result","deferred"):
                summary[key]=data[key]
        print(json.dumps(summary),flush=True)
    except (OSError,ValueError,TypeError,subprocess.TimeoutExpired) as e:
        print(json.dumps({"commerce_audit":"deferred","error":type(e).__name__}),flush=True)

def stage_private_delivery(limit=20):
    """Preserve exact tested ZIPs outside the checkout; not a commercial release."""
    import re,tempfile
    state=STATE.resolve()
    target=state/"commerce-staging"
    result={"schema":1,"updated_at":time.time(),"status":"completed","items":[],"payment_activation":False,"commercial_release":False,"storage_location":"data_directory"}
    def finish():
        from collections import Counter
        result["counts"]=dict(Counter(x["status"] for x in result["items"]))
        # A transfer snapshot belongs next to the exact objects, without local paths.
        if result["status"]=="completed" and result.get("local_staging_root") and (target/"objects").is_dir():
            try:
                control_api.atomic_json(target/"delivery-staging.json",{
                    "schema":1,"commercial_release":False,"payment_activation":False,
                    "items":[x for x in result["items"] if x.get("status")=="staged_exact_zip"]})
                result["transfer_manifest_status"]="ready"
            except OSError:result["transfer_manifest_status"]="deferred"
        control_api.atomic_json(STATE/"delivery-staging.json",result)
        return result
    # The legacy launcher places TITAN-DATA inside the checkout. Preserve its
    # databases and source archives, but stage exact copies outside every Git tree.
    try:
        target,location=control_api.private_staging_root(state,ROOT)
        result["storage_location"]=location
    except (OSError,ValueError):
        result["status"]="external_private_data_required"
        return finish()
    result["local_staging_root"]=str(target)
    try:
        queue=json.loads((STATE/"qualification-queue.json").read_text(encoding="utf8"))
        inventory=json.loads((STATE/"report.json").read_text(encoding="utf8"))
        if queue.get("schema")!=1 or not isinstance(queue.get("items"),list) or not isinstance(inventory.get("inventory"),list):
            raise ValueError("invalid inventory")
    except (OSError,ValueError,TypeError):
        result["status"]="awaiting_inventory"
        return finish()
    # All locally qualified formats may be encrypted and staged privately.
    # Their GUI/browser/Make and business reviews remain mandatory before
    # commercial release. A technical candidate is never a sale approval.
    families={
        "functional_candidate_business_review_required":("utilities",None,True),
        "desktop_candidate_gui_review_required":("utilities","-DESKTOP-V1",True),
        "webapp_candidate_browser_review_required":("local-webapps","-WEBAPP-V1",True),
        "analysis_app_candidate_browser_review_required":("local-webapps","-ANALYSIS-V1",True),
        "make_candidate_import_review_required":("make-editions","-MAKE-V1",False),
        "site_candidate_browser_review_required":("static-sites","-SITE-V1",False),
    }
    def source_allowed(p,status):
        directory,suffix,_=families[status]
        if status=="site_candidate_browser_review_required":
            import format_registry
            module=format_registry.module_for_sku(p.stem)
            if module is not None and module.DIRECTORY=="standalone-sites":
                # Exact registered standalone site identity, not a legacy -SITE-V1 variant.
                directory,suffix=module.DIRECTORY,None
        root=state/"output"/directory
        expected=root.resolve()
        return (expected==root and p.suffix.lower()==".zip" and (suffix is None or p.stem.endswith(suffix))
                and not p.is_symlink() and p.resolve().is_relative_to(expected))
    sources={}
    for entry in inventory["inventory"]:
        if not isinstance(entry,dict) or not isinstance(entry.get("status"),str) or entry["status"] not in families:continue
        status=entry["status"]
        if (any(entry.get(k) is not True for k in ("archive_integrity_passed","privacy_screen_passed","syntax_checked","documentation"))
            or families[status][2] and entry.get("runtime_fixture_passed") is not True
            or not isinstance(entry.get("runtime_checks"),list) or not entry["runtime_checks"]
            or not isinstance(entry.get("path"),str) or not isinstance(entry.get("sha256"),str)):
            continue
        p=Path(entry["path"]).absolute()
        if source_allowed(p,status):
            sources.setdefault((p.stem,entry.get("sha256"),status),[]).append(p)
    objects=target/"objects"
    if objects.resolve()!=objects:
        result["status"]="unsafe_staging_path"
        return finish()
    try:objects.mkdir(parents=True,exist_ok=True)
    except OSError:
        result["status"]="staging_directory_unavailable"
        return finish()
    attempts=0
    def digest(p):
        with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
    # Give previously deferred-by-budget candidates the next turn, even if early items fail repeatedly.
    previous_queued=set()
    try:
        previous=json.loads((STATE/"delivery-staging.json").read_text(encoding="utf8"))
        previous_queued={x["sku"] for x in previous.get("items",[]) if isinstance(x,dict) and x.get("status")=="queued" and isinstance(x.get("sku"),str)}
    except (OSError,ValueError,TypeError,AttributeError):pass
    for item in sorted(queue["items"],key=lambda x:0 if isinstance(x,dict) and isinstance(x.get("sku"),str) and x["sku"] in previous_queued else 1):
        if not isinstance(item,dict) or not isinstance(item.get("status"),str) or item["status"] not in families or item.get("sale_enabled") is not False:continue
        status=item["status"]
        sku=item.get("sku","")
        hashes=item.get("archive_digests",[])
        if not isinstance(sku,str) or not re.fullmatch(r"FLUX-[A-Z0-9-]{1,180}",sku) or not isinstance(hashes,list) or len(hashes)!=1 or not isinstance(hashes[0],str) or not re.fullmatch(r"[a-f0-9]{64}",hashes[0]):continue
        key=hashes[0]
        record={"sku":sku,"sha256":key,"object_key":"objects/"+key+".zip","sale_enabled":False,"commercial_review_required":True,
            "qualification_status":status,"pending_checks":item.get("pending_checks",[])}
        result["items"].append(record)
        candidates=sources.get((sku,key,status),[])
        if not candidates:
            record["status"]="source_unavailable";continue
        dest=objects/(key+".zip")
        try:
            if dest.is_symlink() or dest.resolve()!=dest:
                record["status"]="unsafe_object";continue
            if dest.exists():
                record["status"]="staged_exact_zip" if dest.is_file() and digest(dest)==key else "object_conflict"
                continue
            if attempts>=limit:
                record["status"]="queued";continue
            attempts+=1
            source=next((p for p in candidates if p.is_file() and not p.is_symlink() and source_allowed(p,status) and digest(p)==key),None)
            if source is None:
                record["status"]="source_changed";continue
            # Copy, verify, then install without overwriting an existing immutable object.
            with tempfile.TemporaryDirectory(dir=objects) as d:
                staged=Path(d)/"archive.zip"
                shutil.copyfile(source,staged)
                if digest(staged)!=key:
                    record["status"]="source_changed";continue
                with zipfile.ZipFile(staged) as z:
                    privacy_gate(z)
                try:os.link(staged,dest)
                except FileExistsError:pass
                record["status"]="staged_exact_zip" if not dest.is_symlink() and dest.is_file() and digest(dest)==key else "object_conflict"
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError):
            record["status"]="staging_deferred"
    return finish()

def private_cloud_preflight(staging):
    """Read-only bridge to the existing Vercel planner; never transfer or approve."""
    result={"status":"awaiting_local_staging","counts":{},"network_access":False,"payment_enabled":False}
    if staging.get("status")!="completed" or staging.get("transfer_manifest_status")!="ready":
        return result
    script=ROOT/"flux"/"marketplace"/"vercel"/"plan_blob_transfer.py"
    if not script.is_file():
        result["status"]="planner_missing"
        return result
    try:
        target=Path(staging["local_staging_root"])
        if target.name!="commerce-staging" or target.resolve()!=target:
            raise ValueError("invalid private staging root")
        proc=subprocess.run([sys.executable,str(script),str(target.parent),"--summary"],
            capture_output=True,timeout=180,check=True)
        data=json.loads(proc.stdout.decode("utf8"))
        counts=data["counts"]
        allowed={"ready","awaiting_transfer_approval","invalid_archive"}
        if data.get("schema")!=1 or data.get("commercial_release") is not False or data.get("payment_activation") is not False or not isinstance(counts,dict) or any(k not in allowed or type(v) is not int or v<0 for k,v in counts.items()):
            raise ValueError("invalid private transfer plan")
        result["counts"]=counts
        result["node_available"]=bool(shutil.which("node"))
        result["store_credentials_present"]=bool(os.environ.get("FLUX_BLOB_STORE_ID") and os.environ.get("FLUX_BLOB_TRANSFER_TOKEN"))
        result["transfer_flag_present"]=os.environ.get("FLUX_BLOB_TRANSFER_ENABLED")=="true"
        result["release_sync_flag_present"]=os.environ.get("FLUX_RELEASE_SYNC_ENABLED")=="true"
        result["release_database_configured"]=bool(os.environ.get("FLUX_MARKET_ADMIN_DATABASE_URL"))
        if counts.get("invalid_archive"):result["status"]="archive_review_required"
        elif not counts:result["status"]="no_staged_candidates"
        elif not counts.get("ready"):result["status"]="awaiting_transfer_approvals"
        elif not result["node_available"]:result["status"]="awaiting_node_runtime"
        elif not result["store_credentials_present"]:result["status"]="awaiting_private_store_configuration"
        elif not result["transfer_flag_present"]:result["status"]="awaiting_explicit_transfer_authorization"
        else:result["status"]="local_plan_ready_remote_not_verified"
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as exc:
        result.update(status="preflight_deferred",error=type(exc).__name__)
    return result

def encrypted_staging_preflight(staging, limit=20):
    """Prepare encrypted candidates locally; never publish or activate sales."""
    result={"status":"disabled","counts":{},"payment_enabled":False}
    try:
        import archive_key_windows
    except ImportError:
        if os.environ.get("FLUX_ENCRYPTED_STAGING_ENABLED")=="true":result["status"]="awaiting_archive_key_runtime"
        return result
    if not archive_key_windows.explicitly_enabled(STATE):return result
    if staging.get("transfer_manifest_status")!="ready":
        result["status"]="awaiting_staging";return result
    import re
    try:
        target_for_key=Path(staging["local_staging_root"])
    except (KeyError,TypeError):
        result["status"]="awaiting_master_key" if os.environ.get("FLUX_ENCRYPTED_STAGING_ENABLED")=="true" and not re.fullmatch(r"[a-fA-F0-9]{64}",os.environ.get("FLUX_ARCHIVE_MASTER_HEX","")) else "awaiting_staging";return result
    key_status, master=archive_key_windows.resolve_key(STATE,target_for_key)
    if key_status!="ready":
        result["status"]=key_status;return result
    node=shutil.which("node")
    script=ROOT/"flux"/"marketplace"/"vercel"/"encrypted_cli_v14.mjs"
    if not node or not script.is_file():
        result["status"]="awaiting_runtime";return result
    from collections import Counter
    counts=Counter()
    try:
        target=Path(staging["local_staging_root"])
        output=target/"encrypted"
        if target.resolve()!=target or output.resolve()!=output or any((p/".git").exists() for p in (output,*output.parents)):
            raise ValueError("unsafe staging")
        output.mkdir(exist_ok=True)
        # The historical runner may set TEMP inside a Git checkout. Large
        # encryption/decryption snapshots must remain in the private staging tree.
        temporary=target/"archive-tmp"
        if temporary.resolve()!=temporary or temporary.is_symlink() or any((p/".git").exists() for p in (temporary,*temporary.parents)):
            raise ValueError("unsafe temporary storage")
        temporary.mkdir(mode=0o700,exist_ok=True)
        if temporary.resolve()!=temporary or not temporary.is_dir():raise ValueError("unsafe temporary storage")
        child_env=archive_key_windows.crypto_child_env(master,temporary)
        attempts=0
        existing_attempts=0
        # Rotate existing verification separately so it does not starve new archives.
        cursor_path=output/".verification-cursor.json"
        if cursor_path.is_symlink():raise ValueError("unsafe cursor")
        try: cursors=json.loads(cursor_path.read_text(encoding="utf8"))
        except (OSError,ValueError,TypeError,AttributeError):cursors={}
        if not isinstance(cursors,dict):cursors={}
        cursor=cursors.get("cursor","")
        new_cursor=cursors.get("new_cursor","")
        if not isinstance(new_cursor,str):new_cursor=""
        new_last=new_cursor
        if not isinstance(cursor,str):cursor=""
        last=cursor
        eligible=[]
        pilot_revisions=[]
        try:import pilot_qualification as pilot_module
        except Exception:pilot_module=None
        pilot_targets=getattr(pilot_module,"PILOT_ENCRYPTION_TARGETS",{})
        for item in staging["items"]:
            if item.get("status")!="staged_exact_zip":continue
            sku,key=item["sku"],item["sha256"]
            if not re.fullmatch(r"FLUX-[A-Z0-9-]{1,122}",sku) or not re.fullmatch(r"[a-f0-9]{64}",key):
                counts["unsupported_identity"]+=1;continue
            source=target/"objects"/(key+".zip")
            ident=hashlib.sha256(json.dumps([sku,"v1",key],separators=(",",":")).encode()).hexdigest()
            existing=(output/(ident+".json")).exists() and (output/(ident+".fluxenc")).exists()
            eligible.append((ident,sku,"v1",key,source,existing,False))
        # The existing transfer manifest still contains only its original
        # exact SKU/hash. A qualified revision is encrypted privately under
        # its explicit version, never added to release/transfer approvals.
        try:
            import legacy_titan_qualification
            for sku,version,key,source in legacy_titan_qualification.private_encryption_candidates(STATE,target):
                if not re.fullmatch(r"FLUX-[A-Z0-9-]{1,122}",sku) or not re.fullmatch(r"[a-f0-9]{64}",key) or version not in ("legacy-safe2","legacy-fast3","legacy-pro3"):continue
                ident=hashlib.sha256(json.dumps([sku,version,key],separators=(",",":")).encode()).hexdigest()
                existing=(output/(ident+".json")).exists() and (output/(ident+".fluxenc")).exists()
                eligible.append((ident,sku,version,key,source,existing,True))
                if sku in pilot_targets:
                    pilot_revisions.append((sku,version,key,source))
        except (OSError,ValueError,TypeError,KeyError,ImportError):
            counts["revision_deferred"]+=1
        try:
            import build_apps
            for sku,version,key,source in build_apps.private_ui_candidates(STATE):
                if not re.fullmatch(r"[a-f0-9]{64}",key) or version!=build_apps.ui_revision_version(sku):continue
                ident=hashlib.sha256(json.dumps([sku,version,key],separators=(",",":")).encode()).hexdigest()
                existing=(output/(ident+".json")).exists() and (output/(ident+".fluxenc")).exists()
                eligible.append((ident,sku,version,key,source,existing,True))
        except (OSError,ValueError,TypeError,KeyError,ImportError):
            counts["revision_deferred"]+=1
        for ident,sku,version,key,source,existing,is_revision in sorted(eligible,key=lambda x:(x[5],x[0]<=(cursor if x[5] else new_cursor),x[0])):
            if existing and existing_attempts>=limit:
                counts["revision_queued_verification" if is_revision else "queued_verification"]+=1;continue
            if existing:
                existing_attempts+=1;last=ident
            if not existing and attempts>=limit:
                counts["revision_queued" if is_revision else "queued"]+=1;continue
            if not existing:attempts+=1;new_last=ident
            try:
                if source.is_symlink() or source.resolve()!=source or not source.is_file():raise ValueError("unsafe source")
                with source.open("rb") as stream:
                    if hashlib.file_digest(stream,"sha256").hexdigest()!=key:raise ValueError("source changed")
                proc=subprocess.run([node,str(script),str(source),str(output),str(ROOT),sku,version,"--resume-exact",key],env=child_env,capture_output=True,timeout=60,check=True)
                receipt=json.loads(proc.stdout)
                if receipt.get("sha256")!=key or receipt.get("sku")!=sku or receipt.get("version")!=version or receipt.get("file")!=ident+".fluxenc" or receipt.get("paymentEnabled") is not False:raise ValueError("invalid receipt")
                counts[("revision_" if is_revision else "")+("verified_existing" if existing else "encrypted")]+=1
                # Capture a bounded local pilot proof only after this existing GCM
                # readback succeeded. Never re-encrypt or publish for diagnostics.
                if is_revision and sku in pilot_targets:
                    try:pilot_module.record_pilot_encryption(STATE,target,sku,version,key,source,receipt)
                    except Exception:pass
            except (OSError,ValueError,subprocess.SubprocessError):counts["revision_deferred" if is_revision else "deferred"]+=1
        if existing_attempts or attempts:control_api.atomic_json(cursor_path,{"cursor":last,"new_cursor":new_last})
        result.update(status="local_preparation_complete",counts=dict(counts))
        if pilot_module is not None:
            try:
                batch=pilot_module.pilot_encryption_batch(STATE,target,pilot_revisions)
                if batch is not None:result["pilot_revisions"]=batch
            except Exception:pass
    except (OSError,ValueError,KeyError,TypeError):result.update(status="deferred",counts=dict(counts))
    return result

def encrypted_release_preflight(staging, encrypted):
    """Resume the existing Release publication path; defaults to no network/write."""
    result={"status":"disabled","counts":{},"payment_enabled":False}
    preview=os.environ.get("FLUX_GITHUB_RELEASE_PREVIEW")=="true"
    apply=(os.environ.get("FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED")=="true" and
           os.environ.get("FLUX_GITHUB_RELEASE_AUTOMATION_ENABLED")=="true")
    if not preview and not apply:return result
    if encrypted.get("status")!="local_preparation_complete":
        result["status"]="awaiting_encrypted_staging";return result
    try:
        import archive_key_windows
        target=Path(staging["local_staging_root"])
        private=archive_key_windows.private_path(target)
        if private.name!="commerce-staging" or not private.is_dir():raise ValueError("unsafe private stage")
        temporary=archive_key_windows.private_path(private/"archive-tmp")
        if not temporary.is_dir():raise ValueError("temporary directory unavailable")
        key_status,master=archive_key_windows.resolve_key(STATE,private)
        if key_status!="ready":result["status"]=key_status;return result
        node=shutil.which("node")
        script=ROOT/"flux"/"marketplace"/"vercel"/"publish_encrypted_cli_v16.mjs"
        if not node or not script.is_file():result["status"]="awaiting_runtime";return result
        child_env=archive_key_windows.crypto_child_env(master,temporary)
        names=("FLUX_GITHUB_RELEASE_OWNER","FLUX_GITHUB_RELEASE_REPO","FLUX_GITHUB_RELEASE_ID")
        if not all(os.environ.get(k) for k in names):result["status"]="awaiting_release_configuration";return result
        for k in (*names,"FLUX_GITHUB_RELEASE_MAX_ITEMS","FLUX_GITHUB_RELEASE_MAX_BYTES"):
            if os.environ.get(k):child_env[k]=os.environ[k]
        # Explicit flags are separate from archive encryption. Do not pass an
        # unrelated GitHub catalogue credential, Stripe key or storage token.
        args=[node,str(script),str(private.parent)]
        if apply:
            token=os.environ.get("FLUX_GITHUB_RELEASE_TOKEN")
            if not token:result["status"]="awaiting_release_credentials";return result
            child_env.update(FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED="true",FLUX_GITHUB_RELEASE_TOKEN=token)
            args.append("--apply")
        proc=subprocess.run(args,env=child_env,capture_output=True,timeout=600,check=True)
        report=json.loads(proc.stdout)
        counts=report.get("counts")
        allowed={"awaiting_transfer_approval","awaiting_commercial_review","awaiting_encryption","previously_registered","ready","unsupported_identity"}
        allowed_status={"verified_encrypted_assets","no_new_candidates"} if apply else {"preview"}
        if (report.get("status") not in allowed_status or report.get("paymentEnabled") is not False or report.get("catalogueChanged") is not False or
            not isinstance(counts,dict) or any(k not in allowed or type(v) is not int or v<0 for k,v in counts.items()) or
            any(type(report.get(k)) is not int or report[k]<0 for k in ("selected","verified","uploaded")) or
            not report["uploaded"]<=report["verified"]<=report["selected"]<=50 or
            not apply and (report["verified"] or report["uploaded"])):raise ValueError("invalid publication report")
        result.update(status=report["status"],counts=counts,selected=report["selected"],verified=report["verified"],uploaded=report["uploaded"])
    except (ImportError,OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):result["status"]="release_preflight_deferred"
    return result

def sales_preparation():
    """Stage local candidates and read existing commercial database only; never activate payments."""
    import subprocess
    staging=stage_private_delivery()
    stage_summary={"local_staging_status":staging["status"],"local_staging_counts":staging["counts"],"local_storage_location":staging["storage_location"],"transfer_manifest_status":staging.get("transfer_manifest_status","not_ready")}
    stage_summary["cloud_preflight"]=private_cloud_preflight(staging)
    # Apply only an owner-entered, backup-confirmed DPAPI enrollment at this locked cycle boundary.
    try:
        import archive_key_windows
        stage_summary["archive_key_enrollment"]=archive_key_windows.apply_pending(STATE,ROOT)
    except (OSError,ValueError,TypeError):stage_summary["archive_key_enrollment"]="archive_key_enrollment_deferred"
    stage_summary["encrypted_staging"]=encrypted_staging_preflight(staging)
    stage_summary["encrypted_release"]=encrypted_release_preflight(staging,stage_summary["encrypted_staging"])
    database=os.environ.get("FLUX_MARKET_DB")
    private_root=os.environ.get("FLUX_PRIVATE_FILES")
    if not database or not private_root or not Path(database).is_file() or not Path(private_root).is_dir():
        control_api.atomic_json(STATE/"sales-status.json",{**stage_summary,"status":"awaiting_private_commerce_storage","updated_at":time.time(),"payment_enabled":False})
        print(json.dumps({"sales_preparation":"awaiting_private_commerce_storage",**stage_summary}),flush=True)
        return
    # An explicitly configured private filesystem can receive verified staged
    # archives automatically. Never infer an upload target or use public storage.
    if os.environ.get("FLUX_PRIVATE_IMPORT")=="1":
        webroot=os.environ.get("FLUX_PRIVATE_WEBROOT")
        stage_summary["private_import_status"]="awaiting_explicit_paths"
        if webroot and staging.get("transfer_manifest_status")=="ready":
            try:
                importer=ROOT/"flux"/"marketplace"/"import_private_staging.py"
                proc=subprocess.run([sys.executable,str(importer),"--inbox",staging["local_staging_root"],
                     "--private-root",private_root,"--webroot",webroot,"--apply"],capture_output=True,timeout=180,check=False)
                imported=json.loads(proc.stdout.decode("utf8"))
                stage_summary["private_import_counts"]=imported.get("counts",{})
                stage_summary["private_import_status"]="completed" if proc.returncode==0 else "partial_or_deferred"
            except (OSError,ValueError,TypeError,subprocess.SubprocessError):stage_summary["private_import_status"]="deferred"
    script=ROOT/"flux"/"marketplace"/"prepare_sales.py"
    report=STATE/"sales-preparation.json"
    try:
        proc=subprocess.run([sys.executable,str(script),database,private_root,str(report)],capture_output=True,timeout=180,check=True)
        data=json.loads(report.read_text(encoding="utf8"))
        from collections import Counter
        control_api.atomic_json(STATE/"sales-status.json",{**stage_summary,"status":"completed","updated_at":time.time(),"items":len(data["items"]),"payment_enabled":False})
        print(json.dumps({"sales_preparation":"completed","items":len(data["items"]),"statuses":dict(Counter(x["status"] for x in data["items"])),"payment_activation":False}),flush=True)
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        control_api.atomic_json(STATE/"sales-status.json",{**stage_summary,"status":"deferred","updated_at":time.time(),"error":type(e).__name__,"payment_enabled":False})
        print(json.dumps({"sales_preparation":"deferred","error":type(e).__name__}),flush=True)

# The curated batch/restart test alone takes over half of the innovation suite
# on a reference development machine. Isolate that complete test and retain every
# other exact test ID. Native CI checks this list against unittest discovery.
TITAN_INNOVATION_SHARDS={
    'test_titan_innovation_curated':(
        'test_titan_innovation.InnovationTests.test_curated_workflow_batch_and_restart',
    ),
    'test_titan_innovation_a':(
        'test_titan_innovation.InnovationTests.test_advisory_formula_role_mapping_binds_review_not_product_identity',
        'test_titan_innovation.InnovationTests.test_aggregate_build',
        'test_titan_innovation.InnovationTests.test_allocation_build',
        'test_titan_innovation.InnovationTests.test_auto_review_isolates_unknown_contracts',
        'test_titan_innovation.InnovationTests.test_autonomous_independent_handover_app_queue_pause_proof_and_catalogue',
        'test_titan_innovation.InnovationTests.test_autonomous_independent_quote_site_and_app_share_one_queue_not_one_function',
        'test_titan_innovation.InnovationTests.test_capability_learning_feedback_and_reuse',
        'test_titan_innovation.InnovationTests.test_capability_review_rejects_bad_calculation_and_dead_input',
        'test_titan_innovation.InnovationTests.test_certified_capability_composition_lifecycle',
        'test_titan_innovation.InnovationTests.test_cross_profession_arithmetic_transfer_requires_mapping_and_review',
        'test_titan_innovation.InnovationTests.test_transfer_reopening_is_bounded_and_preserves_unrelated_refusals',
        'test_titan_innovation.InnovationTests.test_composition_refuses_untrusted_and_disconnected_stages',
        'test_titan_innovation.InnovationTests.test_curated_allocation_enters_real_production_queue',
        'test_titan_innovation.InnovationTests.test_curated_unknown_workflow_rejected',
        'test_titan_innovation.InnovationTests.test_distinct_profession_proof_counts_exact_products_not_editions',
        'test_titan_innovation.InnovationTests.test_ecc_autonomous_grammar_excludes_nonmanufacturable_and_uses_feedback',
        'test_titan_innovation.InnovationTests.test_ecc_review_rejection_and_malformed_response_do_not_admit',
        'test_titan_innovation.InnovationTests.test_ecc_roles_share_budget_persist_and_gate_intake',
        'test_titan_innovation.InnovationTests.test_exact_previously_no_fit_recovery_saves_planner_request_not_review',
        'test_titan_innovation.InnovationTests.test_exact_recovery_matches_each_original_research_revision',
        'test_titan_innovation.InnovationTests.test_experimental_failure_does_not_starve_next_candidate',
        'test_titan_innovation.InnovationTests.test_experimental_queue_advances',
        'test_titan_innovation.InnovationTests.test_failed_local_design_gets_bounded_repair_and_new_contract',
        'test_titan_innovation.InnovationTests.test_grammar_revision_reopens_exhausted_without_erasing_history',
        'test_titan_innovation.InnovationTests.test_grouped_capability_independent_reductions_and_tamper',
        'test_titan_innovation.InnovationTests.test_grouped_capability_lifecycle',
        'test_titan_innovation.InnovationTests.test_histogram_autonomous_research_to_exact_archive',
        'test_titan_innovation.InnovationTests.test_intake_deduplicates',
        'test_titan_innovation.InnovationTests.test_integrity_pipeline',
        'test_titan_innovation.InnovationTests.test_linked_pipeline_real_build_without_commercial_approval',
        'test_titan_innovation.InnovationTests.test_local_design_duplicate_not_counted_as_new',
        'test_titan_innovation.InnovationTests.test_local_design_occupation_fairness_and_pending_gate',
    ),
    'test_titan_innovation_b':(
        'test_titan_innovation.InnovationTests.test_local_design_reuses_model_and_preserves_partial_progress',
        'test_titan_innovation.InnovationTests.test_make_rule_all_operators_and_refusal_of_unknown_mapping',
        'test_titan_innovation.InnovationTests.test_missing_evidence',
        'test_titan_innovation.InnovationTests.test_new_profession_engines_independent_oracles_and_safe_inputs',
        'test_titan_innovation.InnovationTests.test_new_profession_functions_independent_oracles',
        'test_titan_innovation.InnovationTests.test_parallel_build_same_factory_pause_and_resume',
        'test_titan_innovation.InnovationTests.test_priority_evaluation_keeps_untrusted_pending',
        'test_titan_innovation.InnovationTests.test_real_approved_build_and_resume',
        'test_titan_innovation.InnovationTests.test_recent_review_matrix_is_bounded_and_does_not_expose_contracts',
        'test_titan_innovation.InnovationTests.test_reconcile_compiler_and_technical_gate',
        'test_titan_innovation.InnovationTests.test_reconsideration',
        'test_titan_innovation.InnovationTests.test_review_context_exposes_fixture_not_unrelated_row_pair',
        'test_titan_innovation.InnovationTests.test_review_lifecycle',
        'test_titan_innovation.InnovationTests.test_reviewed_model_proposals_require_fit_and_complete_contract',
        'test_titan_innovation.InnovationTests.test_reviewed_proposals_prioritize_concrete_need_and_undercovered_job',
        'test_titan_innovation.InnovationTests.test_reviewed_single_request_cycles_rotate_occupations_after_restart',
        'test_titan_innovation.InnovationTests.test_fit_priority_scheduler_preserves_rotation_and_terminal_no_fit',
        'test_titan_innovation.InnovationTests.test_reopened_transfer_gets_bounded_real_planner_slot_and_builds',
        'test_titan_innovation.InnovationTests.test_fit_priority_is_not_contract_admission',
        'test_titan_innovation.InnovationTests.test_sampled_equivalence_is_not_second_capability',
        'test_titan_innovation.InnovationTests.test_self_extension_formula_independent_review_and_real_manufacture',
        'test_titan_innovation.InnovationTests.test_stale_capability_is_revalidated_without_new_identity',
        'test_titan_innovation.InnovationTests.test_structured_no_fit_remains_advisory_and_targeted_reopen',
        'test_titan_innovation.InnovationTests.test_transient_fixture_failure_is_retried_without_fake_pass',
        'test_titan_innovation.InnovationTests.test_v113_generic_launcher_and_immutable_orphan_recovery',
        'test_titan_innovation.InnovationTests.test_v113_need_shortlisting_does_not_offer_false_groups_or_pairs',
        'test_titan_innovation.InnovationTests.test_v113_no_review_or_intake_for_kind_outside_need_menu',
        'test_titan_innovation.InnovationTests.test_v58_exact_reception_and_conversion_oracles',
        'test_titan_innovation.InnovationTests.test_v59_real_work_priority_and_fiction_deferral',
        'test_titan_innovation.InnovationTests.test_v61_capacity_new_workflows_against_independent_oracles',
        'test_titan_innovation.InnovationTests.test_v62_translation_and_retail_against_independent_oracles',
        'test_titan_innovation.InnovationTests.test_v63_serial_burst_rechecks_before_request_preserves_queue',
        'test_titan_innovation.InnovationTests.test_v95_direct_group_design_without_scalar_product',
        'test_titan_innovation.SequenceGapTests.test_exact_recovered_need_to_quality_fixture',
    ),
}
TITAN_SELFTEST_SUITES=("test_titan_queue","test_titan_intelligence",*TITAN_INNOVATION_SHARDS,"test_titan_discovery","test_titan_objects","test_titan_exact_review","test_titan_literal_compare","test_titan_profession_evidence","test_titan_official_sources","test_titan_onet_sources","test_titan_esco_evidence_registry","test_esco_activity_filter","test_titan_web_source_registry","test_standalone_catalogue","test_titan_dataflow","test_titan_typed_ratio","test_titan_storage","test_quality_budget")

def titan_selftest_targets(name):
    return TITAN_INNOVATION_SHARDS.get(name,(name,))


def titan_selftest_fingerprint(root):
    """Bind the checkpoint to every local Python dependency and test source."""
    h=hashlib.sha256()
    for path in sorted(Path(root).glob("*.py")):
        h.update(path.name.encode("utf8")+b"\x00")
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()

def titan_selftest():
    """Checkpoint completed suites; a slow PC resumes instead of restarting all tests."""
    root=Path(__file__).resolve().parent
    STATE.mkdir(parents=True,exist_ok=True)
    fingerprint=titan_selftest_fingerprint(root)
    stamp=STATE/"titan-selftest.sha256"
    checkpoint=STATE/"titan-selftest.json"
    try:
        prior=json.loads(checkpoint.read_text(encoding="utf8"))
        if prior.get("schema")!=2 or prior.get("revision")!=fingerprint or not isinstance(prior.get("suites"),dict):
            prior={}
    except (OSError,ValueError,TypeError,AttributeError):
        prior={}
    def passed(record,name=None):
        expected=len(TITAN_INNOVATION_SHARDS[name]) if name in TITAN_INNOVATION_SHARDS else None
        return isinstance(record,dict) and record.get("passed") is True and record.get("status")=="passed" and record.get("exit_code")==0 and type(record.get("tests_run")) is int and record["tests_run"]>0 and (expected is None or record["tests_run"]==expected)
    suites={name:record for name,record in prior.get("suites",{}).items() if name in TITAN_SELFTEST_SUITES and isinstance(record,dict)}
    if prior.get("status")=="passed" and all(passed(suites.get(name),name) for name in TITAN_SELFTEST_SUITES) and stamp.is_file() and stamp.read_text(encoding="utf8")==fingerprint:
        return True
    def save(status,active=None,code=None):
        completed=[r for n,r in suites.items() if passed(r,n)]
        report={"schema":2,"revision":fingerprint,"passed":status=="passed","status":status,
                "active_suite":active,"exit_code":code,"tests_run":sum(r["tests_run"] for r in completed),
                "failed_tests":[test for r in suites.values() for test in (r["failed_tests"] if isinstance(r.get("failed_tests"),list) else []) if isinstance(test,str)][:30],
                "suites":suites,"updated_at":time.time()}
        control_api.atomic_json(checkpoint,report)
        control_api.atomic_json(STATE/"design-status.json",{"step":"selftest","suite":active,"status":status,"updated_at":time.time(),"pid":os.getpid()})
        print(json.dumps({"titan_selftest":report}),flush=True)
    import re
    for name in TITAN_SELFTEST_SUITES:
        previous=suites.get(name,{})
        if passed(previous,name):continue
        if control_api.load(STATE)["paused"] or control_api.stage_pressure(STATE):
            save("deferred",name)
            return False
        # The previous shared 120-second deadline starved the entire design queue
        # on slower Windows machines. Each suite has its own bounded budget.
        budget=600 if name=="test_titan_innovation_curated" or previous.get("status") in ("timeout","running") else 300
        suites[name]={"status":"running","passed":False,"tests_run":0,"timeout_seconds":budget}
        save("running",name)
        try:
            proc=subprocess.run([sys.executable,"-m","unittest",*titan_selftest_targets(name)],cwd=root,capture_output=True,timeout=budget,
                                env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
        except subprocess.TimeoutExpired:
            suites[name]={"status":"timeout","passed":False,"tests_run":0,"timeout_seconds":budget}
            save("timeout",name)
            return False
        diagnostic=proc.stderr.decode("utf8",errors="replace")
        count=re.search(r"Ran (\d+) tests?",diagnostic)
        failures=re.findall(r"(?m)^(?:FAIL|ERROR): ([^\r\n]+)",diagnostic)[:30]
        ok=proc.returncode==0 and bool(count and int(count.group(1))) and (name not in TITAN_INNOVATION_SHARDS or int(count.group(1))==len(TITAN_INNOVATION_SHARDS[name]))
        suites[name]={"status":"passed" if ok else "failed","passed":ok,"tests_run":int(count.group(1)) if count else 0,
                      "exit_code":proc.returncode,"failed_tests":failures,"timeout_seconds":budget}
        save("running" if ok else "failed",name,proc.returncode)
        if not ok:return False
    if titan_selftest_fingerprint(root)!=fingerprint:
        save("source_changed")
        return False
    save("passed",code=0)
    # Legacy stamp retained for compatibility; the versioned suite report is
    # authoritative and cannot certify a partial or different source revision.
    if not stamp.is_file() or stamp.read_text(encoding="utf8")!=fingerprint:
        tmp=stamp.with_suffix(".tmp")
        tmp.write_text(fingerprint,encoding="utf8")
        tmp.replace(stamp)
    return True

def local_revision_runtime():
    return os.name=='nt' and os.environ.get('GITHUB_ACTIONS')!='true'


def revise_preserved_format(db,state,settings,limits,kind):
    """Qualify existing editions only. Never reactivate automatic clones."""
    if kind not in ('apps','web'):raise ValueError('unknown revision format')
    if not local_revision_runtime() or not limits['prototypes'] or not control_api.enabled(settings,'design_and_build') or not control_api.enabled(settings,kind):
        return {'status':'preserved_no_automatic_variants'}
    try:
        if kind=='apps':
            import build_apps
            return build_apps.produce_webapps(db,state,inspect,privacy_gate,limit=1,revision_only=True)
        import build_web
        return build_web.produce_sites(db,state,inspect,privacy_gate,limit=1,revision_only=True)
    except (OSError,ValueError,sqlite3.Error,subprocess.SubprocessError) as e:
        return {'status':'deferred','error':type(e).__name__}


def titan_plan(settings=None):
    """Persist real generator contracts without duplicating existing archives."""
    from contextlib import closing
    import titan_design
    STATE.mkdir(parents=True,exist_ok=True)
    settings=settings or control_api.load(STATE)
    if not titan_selftest():
        try:
            if json.loads((STATE/"titan-selftest.json").read_text(encoding="utf8")).get("status")=="deferred":
                return {"status":"resource_deferred"}
        except (OSError,ValueError,TypeError):
            pass
        raise RuntimeError('TITAN selftest failed')
    with closing(sqlite3.connect(STATE/"titan-queue.db",timeout=30)) as db:
        import titan_build,titan_queue,build_utilities
        report={}
        resource_decisions={}
        def budget(step,current,reserve=None):
            pending=db.execute("SELECT count(*) FROM innovation_needs WHERE status='review_required'").fetchone()[0]
            decision=control_api.adaptive_budget(current,control_api.resource_snapshot(STATE),pending,serial_ollama=step=="ollama",ollama_reserve_bytes=reserve)
            resource_decisions[step]=decision
            control_api.atomic_json(STATE/"resource-status.json",{"updated_at":time.time(),"stage":step,**decision})
            return decision["limits"]
        def design_status(step,status='running'):
            control_api.atomic_json(STATE/'design-status.json',{'step':step,'status':status,'updated_at':time.time(),'pid':os.getpid()})
        design_status('intake')
        import titan_innovation
        titan_innovation.init(db)
        def local_design_attempt(current):
            # Release unreachable Python objects before sampling; no forced paging
            # or termination of any process on the owner's PC.
            import gc
            gc.collect()
            design_status('ollama')
            enabled=control_api.ollama_enabled(current,STATE)
            model=os.environ.get('FLUX_LOCAL_MODEL','qwen3:4b')
            reserve=control_api.local_ollama_reserve(model,STATE) if enabled else None
            limits=budget("ollama",current,reserve)
            # Reclaim only our own scrollback when a proven Windows console
            # is the last safe opportunity; measure again before admitting work.
            if enabled and not limits["proposals"] and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone() and control_api.relieve_console_memory(STATE,resource_decisions["ollama"]):
                limits=budget("ollama",current,reserve)
            if not limits["proposals"] or not enabled or not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone():
                return None,{"status":"resource_deferred" if not limits["proposals"] and enabled else "disabled_or_source_missing"}
            used=0
            try:
                import titan_local_design
                def before_request():
                    nonlocal used
                    latest=control_api.load(STATE) if (STATE/"factory-control.json").exists() else current
                    if not control_api.ollama_enabled(latest,STATE):return False
                    pending=db.execute("SELECT count(*) FROM innovation_needs WHERE status='review_required'").fetchone()[0]
                    fresh_reserve=control_api.local_ollama_reserve(model,STATE)
                    fresh=control_api.adaptive_budget(latest,control_api.resource_snapshot(STATE),pending,serial_ollama=True,ollama_reserve_bytes=max(reserve or control_api.OLLAMA_DEFAULT_RESERVE,fresh_reserve))
                    resource_decisions["ollama"]=fresh
                    control_api.atomic_json(STATE/"resource-status.json",{"updated_at":time.time(),"stage":"ollama",**fresh})
                    if used>=fresh['limits']['proposals']:return False
                    used+=1
                    return True
                ram=resource_decisions['ollama']['resources'].get('available_memory_bytes')
                warm=not resource_decisions["ollama"]["resources"].get("windows",os.name=="nt") and type(ram) is int and ram>=6*control_api.GIB
                outcome=titan_local_design.run(db,limit=limits['proposals'],model=model,should_continue=lambda:control_api.ollama_enabled(control_api.load(STATE),STATE),review_enabled=True,before_request=before_request,warm_model=warm,request_context=control_api.observe_ollama_request(STATE) if os.name=="nt" else __import__("contextlib").nullcontext)
                control_api.remember_ollama_outcome(STATE,used,outcome)
                return used,outcome
            except Exception as e:
                outcome={'status':'deferred','error':type(e).__name__}
                control_api.remember_ollama_outcome(STATE,used,outcome)
                return used,outcome

        early_result=None
        early_used=None
        # On Windows, try persisted work before catalogue scans and builds
        # following a memory-deferred cycle. All existing memory/CPU gates,
        # model, review, operator settings and request limits remain unchanged.
        try:
            deferred=json.loads((STATE/"titan-plan.json").read_text(encoding="utf8")).get("local_design",{}).get("status")=="resource_deferred"
        except (OSError,ValueError,TypeError,AttributeError):
            deferred=False
        if deferred and control_api.ollama_enabled(settings,STATE) and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone() and control_api.resource_snapshot(STATE).get("windows",os.name=="nt"):
            early_used,early_result=local_design_attempt(settings)
            # No model call was admitted: retry at the ordinary point
            # after other work, in case available memory has recovered.
            if early_used is None:
                early_result=None
        priority_keys=[]
        for kind,contracts in [('rule',build_utilities.RULE_CONTRACTS),('aggregate',build_utilities.AGGREGATE_CONTRACTS),('integrity',build_utilities.INTEGRITY_CONTRACTS),('allocation',build_utilities.ALLOCATION_CONTRACTS),('curated',build_utilities.CURATED_WORKFLOW_CONTRACTS)]:
            for sku,contract in contracts.items():
                priority_keys.append(titan_innovation.intake(db,dict(contract,kind=kind,evidence=('Curated new technical design: ' if kind in ('allocation','curated') else 'Existing curated contract: ')+sku)))
        report['innovation_intake']=titan_innovation.import_needs(db,STATE/'innovation-needs.jsonl')
        import titan_discovery
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        design_status("discovery")
        if control_api.enabled(settings,'design_and_build') and control_api.enabled(settings,"discovery"):
            report['discovery']=titan_discovery.discover(db,ROOT)
            report["occupation_discovery"]=titan_discovery.discover_occupations(db,ROOT)
            if control_api.enabled(settings,"web") and not control_api.stage_pressure(STATE):
                import standalone_catalogue
                try:
                    report["web_catalogue_source"]=standalone_catalogue.admit(db,ROOT)
                    if report["web_catalogue_source"].get("status")=="source_registered":priority_keys.append(standalone_catalogue.IDENTITY)
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as e:
                    report["web_catalogue_source"]={"status":"deferred","error":type(e).__name__}
                import standalone_portfolio
                try:
                    report["web_portfolio_source"]=standalone_portfolio.admit(db,ROOT)
                    if report["web_portfolio_source"].get("status")=="source_registered":priority_keys.append(standalone_portfolio.IDENTITY)
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as e:
                    report["web_portfolio_source"]={"status":"deferred","error":type(e).__name__}
            # Official activity evidence is a distinct source and not an admission.
            # Do not add pressure to a constrained PC or interrupt existing production.
            if not control_api.stage_pressure(STATE):
                import titan_profession_evidence
                try:
                    source_results=titan_profession_evidence.sync_all(db,ROOT,should_continue=lambda:not control_api.stage_pressure(STATE))
                    report["rome_activity_evidence"]=source_results["rome"]
                    report["esco_activity_evidence"]=source_results["esco"]
                    report["onet_activity_evidence"]=source_results["onet"]
                    report["web_economic_context"]=source_results["web_cpa"]
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as e:
                    report["rome_activity_evidence"]={"status":"deferred","error":type(e).__name__}
            else:
                for name in ("rome_activity_evidence","esco_activity_evidence","onet_activity_evidence","web_economic_context"):report[name]={"status":"resource_deferred"}
            if not report['discovery'].get('source_missing') or not report["occupation_discovery"].get("source_missing"):
                report["researched_discovery"]=titan_discovery.register_researched_needs(db)
                report["autonomous_discovery"]=titan_discovery.register_autonomous_needs(db)
                report['discovery_triage']=titan_discovery.classify(db)
                report['deterministic_routing']=titan_discovery.route_contracts(db)
                report['design_backlog']=titan_discovery.design_backlog(db)
        else:report['discovery']={'status':'paused'}
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        # A fully formal source contract needs no model allocation. Give it a
        # bounded independent review slot under the ordinary CPU/RAM budget.
        # Never lower resource thresholds, skip the review, or interfere with
        # pending model reviews; it can progress while Ollama is deferred.
        formal_limits=budget("formal_design",settings)
        if formal_limits["batch"] and control_api.enabled(settings,'design_and_build') and control_api.enabled(settings,'discovery') and control_api.enabled(settings,'innovation_evaluation') and not control_api.stage_pressure(STATE):
            import titan_dataflow_source,titan_typed_ratio_source,titan_local_design
            def formal_continue():
                current=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
                return control_api.enabled(current,'design_and_build') and control_api.enabled(current,'discovery') and control_api.enabled(current,'innovation_evaluation') and not control_api.stage_pressure(STATE)
            if formal_continue():
                try:
                    staged=titan_dataflow_source.recover(db)
                    if not staged and formal_continue():staged=titan_typed_ratio_source.recover(db)
                    formal=titan_local_design.review_pending(db,1,'formal-source-algebra-v1',formal_continue,formal_only=True)
                    report['formal_design']={'staged':staged,**formal}
                except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as e:
                    report['formal_design']={'status':'deferred','error':type(e).__name__}
        else:report['formal_design']={'status':'resource_deferred_or_paused'}
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        design_status("innovation_evaluation")
        limits=budget("innovation_evaluation",settings)
        if limits["batch"] and control_api.enabled(settings,'design_and_build') and control_api.enabled(settings,"innovation_evaluation"):
            report['innovation_evaluation']=titan_innovation.evaluate_pending(db,STATE,limit=limits["batch"],priority_keys=priority_keys)
            report['innovation_review']=titan_innovation.auto_review(db,build_utilities.RULE_CONTRACTS,build_utilities.AGGREGATE_CONTRACTS,curated_integrity=build_utilities.INTEGRITY_CONTRACTS,curated_allocation=build_utilities.ALLOCATION_CONTRACTS,curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)
        else:report['innovation_evaluation']={'status':'paused'}
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        design_status("queue_and_build")
        limits=budget("queue_and_build",settings)
        if limits["batch"] and control_api.enabled(settings,'design_and_build') and control_api.enabled(settings,'approved_build'):titan_design.seed(db)
        import titan_build,titan_queue
        titan_queue.init(db)
        recovery_settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        report["interrupted_claim_recovery"]=(titan_queue.recover_interrupted(db)
            if limits["batch"] and control_api.enabled(recovery_settings,"design_and_build") and control_api.enabled(recovery_settings,"approved_build")
            else {"requeued":0,"review":0,"deferred":True})
        def build_enabled():
            current=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
            return control_api.enabled(current,"design_and_build") and control_api.enabled(current,"approved_build") and not control_api.stage_pressure(STATE)
        def app_build_enabled():
            current=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
            return control_api.enabled(current,"apps")
        def web_build_enabled():
            current=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
            return control_api.enabled(current,"web")
        queue_diagnostic={"batch":limits["batch"],"workers":limits["workers"],
                          "stop":"disabled" if not (control_api.enabled(settings,"design_and_build") and control_api.enabled(settings,"approved_build")) else "budget_zero",
                          "attempted":0,"built":0}
        results=titan_build.run(db,STATE,inspect,privacy_gate,limit=limits["batch"],workers=limits["workers"],should_continue=build_enabled,app_enabled=app_build_enabled,web_enabled=web_build_enabled,diagnostics=queue_diagnostic) if limits["batch"] and control_api.enabled(settings,'design_and_build') and control_api.enabled(settings,"approved_build") else []
        if queue_diagnostic["stop"] in ("disabled","budget_zero"):
            try:
                census=titan_queue.due_counts(db)
                queue_diagnostic.update({k:v for k,v in census.items() if k!="claimable"})
            except (ValueError,TypeError,sqlite3.Error):pass
        report["approved_queue_diagnostic"]=queue_diagnostic
        report.update(titan_queue.metrics(db))
        report['last_batch']=results
        import titan_unique,build_utilities
        report['functional_uniqueness']=titan_unique.audit(build_utilities.PROGRAMS)
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        # A previous memory deferral gets an additional early opportunity, never
        # an additional inference: once a request starts, the cycle's slot is used.
        if early_result is None or (early_used==0 and not early_result.get("formal_reviews",0) and early_result.get("status") in (None,"resource_deferred")):
            _,report["local_design"]=local_design_attempt(settings)
        else:
            report["local_design"]=early_result
        if report['local_design'].get('status')=='service_deferred':
            try:
                current=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
                report["ollama_recovery"]=control_api.recover_local_ollama(STATE,current)
            except (OSError,ValueError) as e:
                report["ollama_recovery"]={"status":"recovery_deferred","error":type(e).__name__}
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        # A newly accepted local contract need not wait for another full scan.
        limits=budget("local_proposal_evaluation",settings)
        remaining=max(0,limits["batch"]-sum(report.get("innovation_evaluation",{}).get(k,0) for k in ("fixture_passed","fixture_failed","deferred")))
        if remaining and report.get("local_design",{}).get("accepted",0) and control_api.enabled(settings,"innovation_evaluation") and control_api.enabled(settings,"design_and_build"):
            design_status("local_proposal_evaluation")
            report["local_proposal_evaluation"]=titan_innovation.evaluate_pending(db,STATE,limit=remaining)
            report["local_proposal_review"]=titan_innovation.auto_review(db,build_utilities.RULE_CONTRACTS,build_utilities.AGGREGATE_CONTRACTS,curated_integrity=build_utilities.INTEGRITY_CONTRACTS,curated_allocation=build_utilities.ALLOCATION_CONTRACTS,curated_workflows=build_utilities.CURATED_WORKFLOW_CONTRACTS)
            settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
            limits=budget("local_proposal_build",settings)
            remaining_build=max(0,limits["batch"]-len(results))
            if remaining_build and control_api.enabled(settings,"design_and_build") and control_api.enabled(settings,"approved_build"):
                design_status("local_proposal_build")
                titan_design.seed(db)
                results.extend(titan_build.run(db,STATE,inspect,privacy_gate,limit=remaining_build,workers=limits["workers"],should_continue=build_enabled,app_enabled=app_build_enabled,web_enabled=web_build_enabled))
                report.update(titan_queue.metrics(db))
                report["last_batch"]=results
                report["functional_uniqueness"]=titan_unique.audit(build_utilities.PROGRAMS)
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        # A wrapper around an existing system is not a new profession-specific product.
        # Keep every existing edition; independent applications/sites still use the
        # existing production builders. Do not spend automatic design cycles on clones.
        report["production_policy"]={"distinct_functions_first":True,"derived_webapps_and_sites":False,
                                     "make_is_paired_format":True,"standalone_app_contracts":True,"standalone_site_contracts":True}
        design_status("webapp_editions")
        report["webapp_editions"]=revise_preserved_format(db,STATE,settings,budget("webapp_editions",settings),"apps")
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        design_status("make_editions")
        limits=budget("make_editions",settings)
        if limits["prototypes"] and control_api.enabled(settings,"design_and_build") and control_api.enabled(settings,"make"):
            import build_make
            try:report["make_editions"]=build_make.produce_rule_editions(db,STATE,inspect,privacy_gate,limit=limits["prototypes"])
            except (OSError,ValueError,sqlite3.Error) as e:report["make_editions"]={"status":"deferred","error":type(e).__name__}
        else:report["make_editions"]={"status":"paused"}
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        design_status("static_sites")
        report["static_sites"]=revise_preserved_format(db,STATE,settings,budget("static_sites",settings),"web")
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        design_status('experimental')
        limits=budget("experimental",settings)
        try:
            report['experimental_batch']=titan_build.run_experimental(db,STATE,inspect,privacy_gate,limit=limits['prototypes']) if limits["prototypes"] and control_api.enabled(settings,'design_and_build') and control_api.enabled(settings,'experimental') else {'status':'paused'}
            db.execute('CREATE TABLE IF NOT EXISTS experimental_builds(sku TEXT PRIMARY KEY,digest TEXT NOT NULL)')
            report['experimental_archives']=db.execute('SELECT count(*) FROM experimental_builds').fetchone()[0]
        except Exception as e:
            report['experimental_batch']={'status':'deferred','error':type(e).__name__}
        settings=control_api.load(STATE) if (STATE/"factory-control.json").exists() else settings
        # Counters must remain accurate even when approved manufacturing is paused.
        titan_innovation.load_approved(db,build_utilities.PROGRAMS)
        report['innovation']=titan_innovation.metrics(db,STATE,build_utilities.PROGRAMS)
        report["design_coverage"]=titan_discovery.design_coverage(db)
        report["design_sources"]=titan_discovery.design_source_counts(db)
        report["resource_decisions"]=resource_decisions
        design_status('cycle','returned')
    report["generated_at"]=time.time()
    tmp=STATE/"titan-plan.tmp"
    tmp.write_text(json.dumps(report,indent=2),encoding="utf8")
    tmp.replace(STATE/"titan-plan.json")
    innovation=report["innovation"]
    print("TITAN | fabrication="+str(innovation["manufactured_products"])+" | prototypes="+str(innovation["verified_experimental_archives"])+" | applications indépendantes="+str(innovation.get("manufactured_standalone_apps",0))+" | sites indépendants="+str(innovation.get("manufactured_standalone_sites",0))+" | total distinct="+str(innovation.get("manufactured_distinct_total",innovation["manufactured_products"]))+" | nouveaux besoins="+str(report.get("discovery",{}).get("new_candidates","-"))+" | revue métier="+str(innovation["needs"].get("business_review_pending",0)),flush=True)

def titan_storage_audit():
    from contextlib import closing
    import titan_storage,titan_objects
    if not titan_selftest():return
    with closing(sqlite3.connect(STATE/"titan-storage.db",timeout=30)) as db:
        report=titan_storage.inventory(db,STATE/"output",limit=100)
        def eligible():
            for p in (STATE/"output").rglob("*.zip"):
                try:
                    with zipfile.ZipFile(p) as z: privacy_gate(z)
                except Exception: continue
                yield p
        report["object_storage"]=titan_objects.ingest(db,eligible(),STATE/"titan-objects",limit=20)
    tmp=STATE/"titan-storage.tmp"
    tmp.write_text(json.dumps(report,indent=2),encoding="utf8")
    tmp.replace(STATE/"titan-storage.json")
    print(json.dumps({"titan_storage":report}),flush=True)


def titan_capacity_audit():
    """Measure fixture throughput at most weekly per successful run."""
    root=Path(__file__).resolve().parent
    report=STATE/"titan-capacity.json"
    if report.exists() and time.time()-report.stat().st_mtime<7*86400:return
    if not titan_selftest():return
    work=STATE/"capacity-temp"
    work.mkdir(parents=True,exist_ok=True)
    proc=subprocess.run([sys.executable,str(root/"titan_capacity.py"),"--root",str(work),"--workers","1" if os.name=="nt" else "2","--limit","12"],cwd=root,capture_output=True,text=True,timeout=300)
    if proc.returncode!=0:
        print(json.dumps({"titan_capacity":"failed","exit_code":proc.returncode}),flush=True)
        return
    data=json.loads(proc.stdout.strip().splitlines()[-1])
    tmp=report.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2),encoding="utf8")
    tmp.replace(report)
    print(json.dumps({"titan_capacity":data}),flush=True)

def throughput_report(stages,started_cycle):
    """Report observed growth, never count a repeated scan as production."""
    def read(name):
        try:
            data=json.loads((STATE/name).read_text(encoding="utf8"))
            return data if isinstance(data,dict) else {}
        except (OSError,ValueError,TypeError):return {}
    prev=read("throughput-status.json")
    metrics=read("metrics.json") if stages.get("inventory_and_publication",{}).get("status")=="returned" else {}
    plan=read("titan-plan.json") if stages.get("design_and_build",{}).get("status")=="returned" else {}
    if metrics.get("timestamp",0)<started_cycle:metrics={}
    if plan.get("generated_at",0)<started_cycle:plan={}
    innovation=plan.get("innovation",{})
    needs=innovation.get("needs",{})
    counters={"unique_skus":metrics.get("unique_skus"),"functional_candidates":metrics.get("functional_candidates"),
              "manufactured_products":innovation.get("manufactured_products"),
              "manufactured_standalone_apps":innovation.get("manufactured_standalone_apps"),
              "manufactured_standalone_sites":innovation.get("manufactured_standalone_sites"),
              "manufactured_distinct_total":innovation.get("manufactured_distinct_total",innovation.get("manufactured_products")),"verified_experimental_archives":innovation.get("verified_experimental_archives"),
              "business_review_pending":needs.get("business_review_pending",0) if plan else None,
              "commercially_qualified":metrics.get("commercially_qualified"),
              "verified_new_capabilities":innovation.get("verified_new_capabilities"),
              "webapp_editions":metrics.get("webapp_editions"),"analysis_apps":metrics.get("analysis_apps"),"make_editions":metrics.get("make_editions"),
              "static_sites":metrics.get("static_sites")}
    previous=prev.get("counters",{})
    delta={k:v-previous[k] if type(v) is int and type(previous.get(k)) is int else None for k,v in counters.items()}
    total_growth=delta["manufactured_distinct_total"]
    if total_growth is None and "manufactured_distinct_total" not in previous:
        total_growth=delta["manufactured_products"]
    known=total_growth is not None
    # Derived formats do not increase the count. Genuine standalone functions do.
    stalled=(int(prev.get("cycles_without_growth",0))+1 if known and total_growth<=0 else 0)
    reasons=[]
    if plan.get("discovery",{}).get("complete"):reasons.append("catalogue_discovery_complete")
    if plan and not plan.get("last_batch"):reasons.append("no_approved_build_returned")
    if needs.get("business_review_pending",0):reasons.append("business_review_pending")
    if plan.get("local_design",{}).get("status") in ("service_deferred","disabled_or_source_missing","resource_deferred"):reasons.append("local_design_"+plan["local_design"]["status"])
    if plan.get("ollama_recovery",{}).get("status"):reasons.append("ollama_recovery_"+plan["ollama_recovery"]["status"])
    for decision in plan.get("resource_decisions",{}).values():
        for reason in decision.get("reasons",[]):
            code="resource_"+reason
            if code not in reasons:reasons.append(code)
    sales=read("sales-status.json") if stages.get("sales_preparation",{}).get("status")=="returned" else {}
    if sales.get("updated_at",0)<started_cycle:sales={}
    if sales.get("status")=="awaiting_private_commerce_storage":reasons.append("awaiting_server_private_storage")
    cloud=sales.get("cloud_preflight",{})
    if isinstance(cloud,dict) and cloud.get("status") not in (None,"local_plan_ready_remote_not_verified"):
        reasons.append("cloud_"+str(cloud["status"]))
    if sales.get("local_staging_status") not in (None,"completed"):reasons.append("local_staging_"+str(sales["local_staging_status"]))
    now=time.time()
    elapsed=now-prev.get("updated_at",now)
    rate=round(total_growth*3600/elapsed,2) if known and elapsed>0 and total_growth>=0 else None
    result={"updated_at":now,"counters":counters,"delta":delta,"cycles_without_growth":stalled,"manufactured_per_hour_observed":rate,"reasons":reasons,
            "local_staging_counts":sales.get("local_staging_counts",{}),"payment_enabled":False}
    control_api.atomic_json(STATE/"throughput-status.json",result)
    print("TITAN | references="+str(counters["unique_skus"])+" | nouveaux produits distincts="+str(total_growth)+" | cycles sans hausse="+str(stalled)+" | causes="+",".join(reasons),flush=True)
    return result

def integrated_cycle():
    """Single ordered production cycle; independent failures are visible and retried."""
    STATE.mkdir(parents=True,exist_ok=True)
    # Optional desktop cockpit: never starts or blocks the production engine.
    if os.name=="nt":
        try:
            from factory_desktop import install_shortcut
            desktop_status=install_shortcut(STATE)
            if desktop_status=="created":print(json.dumps({"factory_desktop":desktop_status}),flush=True)
        except Exception as e:
            print(json.dumps({"factory_desktop":"deferred","error":type(e).__name__}),flush=True)
    stages={}
    started_cycle=time.time()
    def report_cycle(current,phase,settings):
        report={"stages":stages,"updated_at":time.time(),"started_at":started_cycle,
                "current_stage":current,"phase":phase,"pid":os.getpid(),
                "control_updated_at":settings["updated_at"],"paused":settings["paused"],
                "invalid_control":settings.get("invalid",False),
                "commercial_activation":False,"all_stages_verified":False}
        control_api.atomic_json(STATE/"integrated-cycle.json",report)
    settings=control_api.load(STATE)
    if shutil.disk_usage(STATE).free<2*1024**3:
        report_cycle(None,"paused_low_disk",settings)
        return 0
    runtime_status=None
    preflight_pressure=control_api.stage_pressure(STATE) if not settings["paused"] else "operator_pause"
    try:
        if preflight_pressure:raise ValueError("preflight deferred")
        import node_runtime
        runtime_status=node_runtime.prepare(STATE,ROOT,settings)
    except (OSError,ValueError,TypeError):
        print(json.dumps({"node_runtime":"deferred"}),flush=True)
    # Historical stock intake is separate from manufacturing and is bounded, private and no-clobber.
    try:
        if control_api.load(STATE)["paused"] or control_api.stage_pressure(STATE):raise ValueError("heritage deferred")
        import heritage_recovery
        heritage_recovery.tick(STATE,ROOT,settings,inspect_members,privacy_gate)
        import heritage_qualification
        if not heritage_qualification.tick(STATE,ROOT,settings,inspect_members,privacy_gate):
            import legacy_titan_qualification
            legacy_titan_qualification.run_fair(STATE,ROOT,settings,inspect_members,privacy_gate)
    except (OSError,ValueError,TypeError,RuntimeError,subprocess.SubprocessError):
        pass
    for name,action in (("design_and_build",lambda s:titan_plan(s)),("production",lambda s:progressive(s)),
                        ("inventory_and_publication",lambda s:cycle(publish=control_api.enabled(s,"publication"))),
                        ("storage",lambda s:titan_storage_audit()),("commerce_tests",lambda s:commerce_audit()),
                        ("sales_preparation",lambda s:sales_preparation()),("capacity",lambda s:titan_capacity_audit())):
        settings=control_api.load(STATE)
        if not control_api.enabled(settings,name):
            stages[name]={"status":"paused"}
            report_cycle(None,"between_stages",settings)
            continue
        pressure=control_api.stage_pressure(STATE)
        if pressure:
            stages[name]={"status":"paused","reason":pressure}
            report_cycle(None,"between_stages",settings)
            continue
        if name=="sales_preparation" and stages.get("inventory_and_publication",{}).get("status")!="returned":
            stages[name]={"status":"paused","reason":"awaiting_current_inventory"}
            report_cycle(None,"between_stages",settings)
            continue
        started=time.time()
        stages[name]={"status":"running","started_at":started}
        report_cycle(name,"running",settings)
        try:
            outcome=action(settings)
            failed_families=sorted(family for family,detail in outcome.items()
                if isinstance(detail,dict) and detail.get("status")=="failed") if name=="production" and isinstance(outcome,dict) else []
            stages[name]={"status":"returned","seconds":round(time.time()-started,2)}
            if failed_families:
                stages[name].update(status="failed",error="family_failure",failed_families=failed_families)
        except Exception as e:
            stages[name]={"status":"failed","error":type(e).__name__}
            print(json.dumps({"stage":name,**stages[name]}),flush=True)
        report_cycle(None,"between_stages",settings)
    report_cycle(None,"paused" if settings["paused"] else "cycle_finished",settings)
    throughput_report(stages,started_cycle)
    if runtime_status=="runtime_pending" and not control_api.load(STATE)["paused"] and not control_api.stage_pressure(STATE):
        try:node_runtime.finish_preparation(STATE,ROOT,control_api.load(STATE),runtime_status)
        except (OSError,ValueError,TypeError):print(json.dumps({"node_runtime":"deferred"}),flush=True)
    return int(any(stage["status"]=="failed" for stage in stages.values()))

class CycleLockError(RuntimeError):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def acquire_cycle_lock(state):
    """Exclusive non-blocking local OS lock, shared by all factory launchers."""
    import errno
    handle = None
    try:
        state = Path(state).resolve()
        state.mkdir(parents=True, exist_ok=True)
        # Never truncate or unlink the lock file: another process may hold its inode.
        handle = (state / "cycle.lock").open("a+b")
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            # Byte-range locks can extend beyond EOF, including an empty lock file.
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        elif os.name == "posix":
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            raise OSError("unsupported lock platform")
        return handle
    except (OSError, ImportError, RuntimeError) as exc:
        if handle is not None:
            handle.close()
        if isinstance(exc, OSError) and handle is not None and exc.errno in (
                errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK):
            raise CycleLockError(75, "cycle_already_running") from None
        raise CycleLockError(1, "cycle_lock_unavailable") from None



def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--build",action="store_true")
    parser.add_argument("--progressive",action="store_true")
    args=parser.parse_args()
    if os.name=="nt":
        control_api.lower_worker_priority()
        import python_runtime
        delegated=python_runtime.handoff(STATE,ROOT,Path(__file__),sys.argv[1:])
        if delegated is not None:return delegated
    while True:
        try:
            lock = acquire_cycle_lock(STATE)
        except CycleLockError as exc:
            # Do not overwrite another process's reports or falsely report success.
            print(json.dumps({"phase": exc.reason, "exit_code": exc.code}), flush=True)
            return exc.code
        # Closing releases the OS lock, also after exceptions or process termination.
        with lock:
            if args.progressive:
                import remote_diagnostics,titan_queue
                with titan_queue.cycle_owner(STATE,lock),remote_diagnostics.monitor(STATE):
                    result=integrated_cycle()
            else:
                if args.build: manufacture()
                cycle()
                result=0
        if args.progressive and os.name=="nt":
            import python_runtime
            cutover=python_runtime.schedule_idle_cutover(STATE,ROOT,int(result or 0))
            # Do not race a launcher migration. Only the exact idle independent
            # runner can be recycled, once per prolonged zero-growth episode.
            if cutover in ("not_required","restart_complete","cadence_current"):
                python_runtime.schedule_idle_cutover(STATE,ROOT,int(result or 0),memory_recycle=True)
        if not args.watch:return int(result or 0)
        # Retry the persistent queue even when a family failed; the per-family
        # retry_state already applies bounded backoff.
        time.sleep(300)
if __name__=="__main__":raise SystemExit(main())

