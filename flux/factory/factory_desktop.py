"""Windows cockpit and bounded operator controls for the existing FLUX TITAN engine."""
import argparse, base64, json, os, subprocess, sys, time
from pathlib import Path
from datetime import datetime

HERE = Path(__file__).resolve().parent
NAME = "FLUX TITAN - Factory"
REPORTS = ("metrics", "titan-plan", "titan-selftest", "integrated-cycle",
           "titan-storage", "runner-status", "sales-preparation", "catalog-candidates",
           "qualification-queue", "publication-status", "sales-status", "family-status", "design-status",
           "throughput-status", "delivery-staging", "public-catalog", "resource-status", "handover-status")
MAX_REPORT = 16 * 1024 * 1024
import factory_control as control_api

def default_data():
    return Path(os.environ.get("FLUX_TITAN_DATA", str(HERE.parents[1] / "TITAN-DATA")))

def read_report(data, name):
    if name not in REPORTS:
        raise ValueError("unknown report")
    try:
        path = Path(data) / (name + ".json")
        with path.open("rb") as f:
            raw = f.read(MAX_REPORT + 1)
        if len(raw) > MAX_REPORT:
            return None
        value = json.loads(raw.decode("utf-8-sig"))
        return value if isinstance(value, dict) else None
    except (OSError, UnicodeError, ValueError):
        return None

def snapshot(data):
    return {name: read_report(data, name) for name in REPORTS}

def mapping(value):
    return value if isinstance(value, dict) else {}

def count(value):
    return f"{value:,}".replace(",", " ") if type(value) is int and value >= 0 else "—"

def stamp(value):
    try:
        return datetime.fromtimestamp(float(value)).strftime("%d/%m/%Y %H:%M:%S")
    except (ValueError, TypeError, OSError, OverflowError):
        return "—"

def runner_health(report, now=None):
    """Report freshness, never claim a process is alive from a file alone."""
    report = mapping(report)
    now = time.time() if now is None else now
    try:
        updated = datetime.fromisoformat(report["utc"].replace("Z", "+00:00"))
        if updated.tzinfo is None:
            raise ValueError("timezone missing")
        age = now - updated.timestamp()
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return ("Non confirmé", "Aucun rapport du lanceur")
    if age < 0 or age > 1200:
        return ("Rapport ancien", "Dernier signal : " + str(round(age)) + " s")
    if report.get("suspected_stall") is True:
        return ("Blocage suspecté", "Étape : " + str(report.get("stage") or "inconnue") +
                " / " + str(report.get("progress_age_seconds", report.get("stage_age_seconds", "—"))) + " s sans progression observée")
    return (str(report.get("phase", "rapport historique")),
            "Synchronisation : " + str(report.get("sync", "—")) + " / signal : " + str(round(age)) + " s")

def summary(reports, now=None):
    metrics = mapping(reports.get("metrics"))
    plan = mapping(reports.get("titan-plan"))
    innovation = mapping(plan.get("innovation"))
    needs = mapping(innovation.get("needs"))
    tests = mapping(reports.get("titan-selftest"))
    cycle = mapping(reports.get("integrated-cycle"))
    ts = metrics.get("timestamp")
    now = time.time() if now is None else now
    try:
        age = now - float(ts)
        freshness = "Rapport récent" if 0 <= age <= 900 else "Rapport ancien ou horloge différente"
    except (ValueError, TypeError):
        freshness = "Aucun rapport de production lisible"
    return {
        "archives": count(metrics.get("unique_archives")),
        "manufactured": count(innovation.get("manufactured_distinct_total",innovation.get("manufactured_products"))),
        "manufactured_standalone_apps":count(innovation.get("manufactured_standalone_apps")),
        "manufactured_standalone_sites":count(innovation.get("manufactured_standalone_sites")),
        "functional": count(metrics.get("functional_candidates")),
        "approved": count(needs.get("design_approved")),
        "experimental": count(innovation.get("verified_experimental_archives")),
        "commercial": count(metrics.get("commercially_qualified")),
        "tests": (count(tests.get("tests_run")) + " réussis") if tests.get("passed") is True else ("Échec" if tests.get("passed") is False else "—"),
        "freshness": freshness,
        "updated": stamp(ts),
        "cycle_updated": stamp(cycle.get("updated_at")),
        "disk": f"{metrics['disk_free_bytes']/1024**3:.1f} Gio" if type(metrics.get("disk_free_bytes")) is int else "—",
    }

def commerce_summary(reports, now=None):
    """Report each real gate separately. Per-cycle encryption is not total stock."""
    now=time.time() if now is None else now
    sales=mapping(reports.get("sales-status"));pub=mapping(reports.get("publication-status"))
    staging=mapping(sales.get("local_staging_counts"))
    cipher=mapping(sales.get("encrypted_staging"));enc=mapping(cipher.get("counts"))
    release=mapping(sales.get("encrypted_release"));transfer=mapping(sales.get("cloud_preflight"))
    metrics=mapping(reports.get("metrics"));flow=mapping(reports.get("throughput-status"))
    plan=mapping(reports.get("titan-plan"));innovation=mapping(plan.get("innovation"))
    target=plan.get("target");made=innovation.get("manufactured_distinct_total",innovation.get("manufactured_products"))
    def fresh(report,key="updated_at"):
        t=report.get(key)
        return type(t) in (float,int) and 0<=now-t<=1200
    def stage(report,key):
        return str(report.get(key,"Non confirmé")) if report else "Non confirmé"
    return {
        "target":count(target),"made":count(made),
        "remaining":count(max(0,target-made)) if type(target) is int and target>0 and type(made) is int and made>=0 else "—",
        "cycles_without_growth":count(flow.get("cycles_without_growth")),
        "last_growth":count(mapping(flow.get("delta")).get("manufactured_distinct_total",mapping(flow.get("delta")).get("manufactured_products"))),
        "rate":f"{flow['manufactured_per_hour_observed']:.2f} / h" if fresh(flow) and type(flow.get("manufactured_per_hour_observed")) in (float,int) and 0<=flow["manufactured_per_hour_observed"]<1e12 else "—",
        "local_skus":count(metrics.get("unique_skus")),"commercial":count(metrics.get("commercially_qualified")),
        "staged":count(staging.get("staged_exact_zip",0)) if sales and isinstance(sales.get("local_staging_counts"),dict) else "—",
        "staging_queue":count(staging.get("queued",0)) if sales and isinstance(sales.get("local_staging_counts"),dict) else "—",
        "cipher_new":count(enc.get("encrypted",0)) if cipher.get("status")=="local_preparation_complete" else "—",
        "cipher_verified":count(enc.get("verified_existing",0)) if cipher.get("status")=="local_preparation_complete" else "—",
        "cipher_queue":count(enc.get("queued",0)) if cipher.get("status")=="local_preparation_complete" else "—",
        "cipher_errors":count(enc.get("deferred",0)) if cipher.get("status")=="local_preparation_complete" else "—",
        "publication_state":stage(pub,"status"),"public_count":count(pub.get("remote_count")),
        "public_added":count(pub.get("added_metadata")),"local_metadata":count(pub.get("eligible_metadata")),
        "publication_time":stamp(pub.get("updated_at")),"publication_fresh":fresh(pub),
        "staging_state":stage(sales,"local_staging_status"),"cipher_state":stage(cipher,"status"),
        "release_state":stage(release,"status"),"release_uploaded":count(release.get("uploaded")),
        "transfer_state":stage(transfer,"status"),"sales_state":stage(sales,"status"),
        "sales_time":stamp(sales.get("updated_at")),"sales_fresh":fresh(sales),
        "payment":"Non activé dans TITAN" if sales.get("payment_enabled") is False and pub.get("payment_enabled") is False else "Non confirmé — aucune activation depuis Factory",
    }

def stock_rows(reports,query="",kind="Tous",limit=500):
    """Join only exact SKU/SHA pairs. Export metadata is not proof of public availability."""
    import re
    def rows(report_key,field):
        value=mapping(reports.get(report_key)).get(field,[])
        return (r for r in value if isinstance(r,dict)) if isinstance(value,list) else ()
    def valid(sku,digest):
        return isinstance(sku,str) and re.fullmatch(r"FLUX-[A-Z0-9-]{1,180}",sku) and isinstance(digest,str) and re.fullmatch(r"[a-f0-9]{64}",digest)
    staged={};public={}
    for row in rows("delivery-staging","items"):
        sku,sha=row.get("sku"),row.get("sha256")
        if valid(sku,sha):staged[(sku,sha)]=row.get("status")
    for row in rows("public-catalog","products"):
        sku,sha=row.get("sku"),row.get("sha256")
        if valid(sku,sha) and row.get("brand")=="LEVIF FLUX":public[(sku,sha)]=row
    selected=[];total=0
    query=query.strip().casefold()
    for row in rows("catalog-candidates","products"):
        sku=row.get("sku");variants=row.get("variants")
        if not isinstance(variants,list):continue
        for variant in variants:
            if not isinstance(variant,dict):continue
            sha=variant.get("sha256")
            if not valid(sku,sha):continue
            export=public.get((sku,sha),{})
            family=export.get("family","Non classé")
            if family not in ("Python","Make","Web","Application"):family="Non classé"
            title=str(export.get("title") or sku)[:180]
            stage=staged.get((sku,sha))
            if row.get("status")=="version_conflict":status="Conflit de version"
            elif stage=="staged_exact_zip":status="ZIP privé vérifié"
            elif stage=="queued":status="ZIP en attente"
            elif stage:status="Contrôle requis"
            else:status="Non confirmé"
            if kind!="Tous" and family!=kind:continue
            if query not in (sku+" "+title+" "+sha+" "+status).casefold():continue
            total+=1
            if len(selected)<limit:
                selected.append((sku,title,family,status,"Métadonnée exportée" if export else "Non exportée / inconnue",sha[:12]))
    return selected,total

SITE_URLS={"Accueil FLUX":"https://levif-art.fr/flux/","Catalogue public":"https://levif-art.fr/flux/produits/",
           "Recherche":"https://levif-art.fr/flux/recherche/","Métiers":"https://levif-art.fr/flux/metiers/"}
def check_public_site():
    """Operator-triggered, bounded public GET, no cookies, credentials or payment."""
    from urllib import request,error
    from urllib.parse import urlsplit
    class NoRedirect(request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=request.build_opener(NoRedirect)
    results=[]
    for label,url in SITE_URLS.items():
        try:
            with opener.open(request.Request(url,headers={"User-Agent":"FLUX-TITAN-Factory/1","Accept":"text/html"}),timeout=6) as response:
                if urlsplit(response.geturl()).hostname!="levif-art.fr":raise ValueError("unapproved host")
                code=response.status
                response.read(1024)
            results.append((label,f"HTTP {code}" if type(code) is int else "Réponse inconnue"))
        except error.HTTPError as ex:results.append((label,f"HTTP {ex.code} (non vérifié)"))
        except (OSError,ValueError):results.append((label,"Indisponible / non vérifié"))
    return "\n".join(label+" : "+status for label,status in results)+"\n\nContrôle de disponibilité HTTP uniquement, pas de test de vente."

def set_publication_enabled(data,enabled):
    """Reuse the existing engine switch; only metadata publication, never payments."""
    if type(enabled) is not bool:raise ValueError("invalid publication switch")
    settings=control_api.load(data)
    if settings.get("invalid"):return "Configuration invalide : aucune modification."
    if settings["modules"]["publication"]!=enabled:
        settings["modules"]["publication"]=enabled
        control_api.save(data,settings)
    return "Publication des métadonnées autorisée au prochain cycle." if enabled else "Publication des métadonnées suspendue au prochain cycle."

def ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"

def install_shortcut(data, desktop=None):
    """Idempotent: never launch the engine or replace an existing shortcut."""
    if os.name != "nt":
        return "not_windows"
    data = Path(data).resolve()
    exe = Path(sys.executable).with_name("pythonw.exe")
    if not exe.is_file():
        raise FileNotFoundError("pythonw.exe")
    args = subprocess.list2cmdline([str(Path(__file__).resolve()), "--data", str(data)])
    folder = ("[Environment]::GetFolderPath('DesktopDirectory')" if desktop is None
              else ps_quote(Path(desktop).resolve()))
    script = (
        "$ErrorActionPreference='Stop'; $desktop=" + folder + ";"
        "if (-not $desktop -or -not (Test-Path -LiteralPath $desktop -PathType Container)) {throw 'Desktop unavailable'};"
        "$link=Join-Path $desktop " + ps_quote(NAME + ".lnk") + ";"
        "if (Test-Path -LiteralPath $link) {Write-Output 'exists'; exit 0};"
        "$shell=New-Object -ComObject WScript.Shell;"
        "$shortcut=$shell.CreateShortcut($link);"
        "$shortcut.TargetPath=" + ps_quote(exe) + ";"
        "$shortcut.Arguments=" + ps_quote(args) + ";"
        "$shortcut.WorkingDirectory=" + ps_quote(HERE) + ";"
        "$shortcut.Description='FLUX TITAN - suivi local en lecture seule';"
        "$shortcut.Save(); Write-Output 'created';"
    )
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                            capture_output=True, text=True, timeout=20, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return result.stdout.strip()

def other_project_runtime(executable=None,source=None):
    """Refuse secret entry when the observed FLUX UI executable/source belongs to another named project."""
    import re
    # Match path components, not user names or unrelated environment variables.
    text=" ".join(str(x) for x in (executable or sys.executable,source or Path(__file__).resolve()))
    return bool(re.search(r"(?i)(?:^|[\\\\/ ])(?:c?labieo|riko)(?=[_\\\\/ .-]|brain|industry|$)",text))

def runtime_category(value):
    """Report only a fixed project category, never a path."""
    import re
    text=str(value or "")
    if re.search(r"(?i)(?:^|[\\\\/ ])c?labieo(?=[_\\\\/ .-]|$)",text):return "labieo"
    if re.search(r"(?i)(?:^|[\\\\/ ])riko(?=[_\\\\/ .-]|brain|industry|$)",text):return "riko"
    if re.search(r"(?i)(?:^|[\\\\/ ])(?:flux[-_ ](?:titan|python)|LEVIF-SITE-3\.1-main|LEVIF-SITE-GITHUB)(?=[_\\\\/ .-]|$)",text):return "flux"
    if not text:return "unknown"
    if re.search(r"(?i)[\\\\/](?:Python(?:3\d{2})?|Programs[\\\\/]Python|hostedtoolcache[\\\\/]windows[\\\\/]Python)[\\\\/]",text):return "system"
    return "other"

def native_desktop_folder():
    import ctypes as c, uuid
    guid=(c.c_ubyte*16).from_buffer_copy(uuid.UUID("B4BFCC3A-DB2C-424C-B029-7FE99A87C641").bytes_le)
    shell=c.WinDLL("shell32");ole=c.WinDLL("ole32")
    shell.SHGetKnownFolderPath.argtypes=[c.c_void_p,c.c_ulong,c.c_void_p,c.POINTER(c.c_void_p)]
    shell.SHGetKnownFolderPath.restype=c.c_long
    ole.CoTaskMemFree.argtypes=[c.c_void_p]
    out=c.c_void_p()
    if shell.SHGetKnownFolderPath(c.byref(guid),0,None,c.byref(out))<0 or not out.value:
        raise OSError("desktop unavailable")
    try:return Path(c.wstring_at(out)).resolve()
    finally:ole.CoTaskMemFree(out)

def native_shell_link(path,new_target=None,new_workdir=None,new_arguments=None):
    """Use Windows IShellLinkW/IPersistFile directly, without a console or Resolve()."""
    import ctypes as c,uuid
    if os.name!="nt":raise OSError("Windows required")
    Guid=c.c_ubyte*16
    def guid(g):return Guid.from_buffer_copy(uuid.UUID(g).bytes_le)
    def check(hr):
        if hr<0:raise OSError("native shortcut operation refused")
    def method(obj,index,ret,*args):
        table=c.cast(obj,c.POINTER(c.POINTER(c.c_void_p))).contents
        return c.WINFUNCTYPE(ret,c.c_void_p,*args)(table[index])
    ole=c.WinDLL("ole32")
    ole.CoInitializeEx.argtypes=[c.c_void_p,c.c_ulong];ole.CoInitializeEx.restype=c.c_long
    ole.CoUninitialize.argtypes=[];ole.CoUninitialize.restype=None
    ole.CoCreateInstance.argtypes=[c.c_void_p,c.c_void_p,c.c_ulong,c.c_void_p,c.POINTER(c.c_void_p)]
    ole.CoCreateInstance.restype=c.c_long
    hr=ole.CoInitializeEx(None,2)
    if hr<0 and (hr&0xffffffff)!=0x80010106:check(hr)
    initialized=hr>=0
    link=c.c_void_p();persist=c.c_void_p()
    try:
        cls=guid("00021401-0000-0000-C000-000000000046");iid=guid("000214F9-0000-0000-C000-000000000046")
        check(ole.CoCreateInstance(c.byref(cls),None,1,c.byref(iid),c.byref(link)))
        pid=guid("0000010b-0000-0000-C000-000000000046")
        check(method(link,0,c.c_long,c.c_void_p,c.POINTER(c.c_void_p))(link,c.byref(pid),c.byref(persist)))
        changing=new_target is not None or new_workdir is not None or new_arguments is not None
        check(method(persist,5,c.c_long,c.c_wchar_p,c.c_ulong)(persist,str(path),2 if changing else 0))
        if new_target is not None:check(method(link,20,c.c_long,c.c_wchar_p)(link,str(new_target)))
        if new_workdir is not None:check(method(link,9,c.c_long,c.c_wchar_p)(link,str(new_workdir)))
        if new_arguments is not None:check(method(link,11,c.c_long,c.c_wchar_p)(link,new_arguments))
        if changing:check(method(persist,6,c.c_long,c.c_wchar_p,c.c_int)(persist,str(path),1))
        target=c.create_unicode_buffer(32768);args=c.create_unicode_buffer(32768);work=c.create_unicode_buffer(32768)
        check(method(link,3,c.c_long,c.c_wchar_p,c.c_int,c.c_void_p,c.c_ulong)(link,target,len(target),None,4))
        check(method(link,10,c.c_long,c.c_wchar_p,c.c_int)(link,args,len(args)))
        check(method(link,8,c.c_long,c.c_wchar_p,c.c_int)(link,work,len(work)))
        return target.value,args.value,work.value
    finally:
        if persist.value:method(persist,2,c.c_ulong)(persist)
        if link.value:method(link,2,c.c_ulong)(link)
        if initialized:ole.CoUninitialize()

def check_flux_shortcut(data,desktop,approved,target,expected):
    """Repair only a named existing FLUX shortcut with exact FLUX args, preserving backup."""
    import tempfile,shutil,hashlib
    out={"shortcut":"unknown","shortcut_workdir":"unknown","shortcut_flux":False,"repair":"not_required"}
    try:
        desk=native_desktop_folder() if desktop is None else Path(desktop).resolve()
        link=desk/(NAME+".lnk")
        if not link.is_file():return out
        if link.is_symlink() or link.resolve()!=link or getattr(link.lstat(),"st_file_attributes",0)&0x400 or link.stat().st_size>1_000_000:raise ValueError("unsafe shortcut")
        prior=link.read_bytes();old,args,work=native_shell_link(link)
        out["shortcut"]=runtime_category(old);out["shortcut_workdir"]=runtime_category(work)
        out["shortcut_flux"]=args in expected
        wrong_target=out["shortcut"] in ("labieo","riko")
        wrong_work=out["shortcut_workdir"] in ("labieo","riko")
        isolated_args="-E -s -S -B "
        own_target=approved and os.path.normcase(old)==os.path.normcase(str(target))
        needs_args=approved and out["shortcut_flux"] and (wrong_target or own_target) and not args.startswith(isolated_args)
        if not wrong_target and not wrong_work and not needs_args:return out
        if not out["shortcut_flux"]:out["repair"]="refused_unknown_shortcut";return out
        if wrong_target and not approved:out["repair"]="awaiting_independent_runtime";return out
        # exact argument comparison also binds the FLUX script and its data.
        script=expected[args];correct_work=script.parent
        replacement=target if wrong_target else None
        new_work=correct_work if wrong_work else None
        new_args=isolated_args+args if needs_args else None
        digest=hashlib.sha256(prior).hexdigest()
        backup=data/("flux-desktop-shortcut-"+digest[:16]+".lnk")
        if backup.exists():
            if backup.is_symlink() or backup.read_bytes()!=prior:raise ValueError("shortcut backup conflict")
        else:
            with backup.open("xb") as f:f.write(prior);f.flush();os.fsync(f.fileno())
        fd,tmp=tempfile.mkstemp(suffix=".lnk",dir=desk);os.close(fd);tmp=Path(tmp)
        try:
            shutil.copyfile(link,tmp)
            native_shell_link(tmp,replacement,new_work,new_args)
            new,args2,work2=native_shell_link(tmp)
            if args2!=(new_args or args) or replacement is not None and os.path.normcase(new)!=os.path.normcase(str(replacement)) or new_work is not None and os.path.normcase(work2)!=os.path.normcase(str(new_work)):raise ValueError("shortcut readback mismatch")
            if link.read_bytes()!=prior:raise ValueError("shortcut changed concurrently")
            updated=tmp.read_bytes();os.replace(tmp,link)
            try:
                if link.read_bytes()!=updated or native_shell_link(link)!=(new,args2,work2):raise ValueError("shortcut replacement mismatch")
            except Exception:
                if link.read_bytes()==updated:
                    with tempfile.NamedTemporaryFile(dir=desk,suffix=".lnk",delete=False) as f:
                        restore=Path(f.name);f.write(prior)
                    try:os.replace(restore,link)
                    finally:restore.unlink(missing_ok=True)
                raise
            out["repair"]="repaired"
        finally:tmp.unlink(missing_ok=True)
    except (OSError,ValueError,TypeError):out["repair"]="deferred"
    return out

def runtime_isolation_check(data,desktop=None):
    """Inspect actual FLUX paths, repair only verified FLUX shortcut. Transmit fixed categories."""
    data=Path(data).resolve()
    report={"v":1,"kind":"runtime_isolation","t":int(time.time()),"runner":runtime_category(sys.executable),
            "cockpit":[],"enrollment":[],"shortcut":"unknown","shortcut_workdir":"unknown","shortcut_flux":False,
            "terminal_default":"unknown","repair":"unavailable","parent_runner":"unknown","cockpit_refresh":"not_required",
            "labieo_periodic_checked":False,"labieo_15m_tasks":0,"labieo_15m_recent":False,"labieo_15m_install":False,
            "labieo_sync_present":False,"labieo_sync_enabled":False,"labieo_sync_console":False,"labieo_15m_console":False}
    if os.name!="nt":return report
    try:
        receipt=data/"headless-cutover.json"
        if receipt.is_file() and not receipt.is_symlink() and receipt.stat().st_size<=4096:
            r=json.loads(receipt.read_text(encoding="utf-8-sig"))
            value=r.get("status")
            if value in {"checking","armed","headless_unverified","headless_cycle_busy","headless_task_changed","headless_not_idle","headless_active_worker","headless_memory_recovered","headless_restart_requested","headless_watchdog_race","headless_target_changed","headless_action_verified","headless_rolled_back","headless_deferred","headless_start_observed","headless_start_unconfirmed"}:
                report["headless_cutover"]=value
    except (OSError,ValueError,TypeError,AttributeError):pass
    exe=Path(sys.executable).resolve();candidate=exe.with_name("pythonw.exe")
    approved=(sys.version_info[:2]==(3,12) and report["runner"] in ("system","flux") and candidate.is_file()
              and candidate.resolve()==candidate and not candidate.is_symlink())
    root=Path(__file__).resolve().parents[2]
    choices={root,data.parent,root.parent/"LEVIF-SITE-GITHUB",root.parent/"FLUX-TITAN-RUNTIME"}
    expected={subprocess.list2cmdline([str(p/"flux/factory/factory_desktop.py"),"--data",str(data)]):p/"flux/factory/factory_desktop.py"
          for p in choices if (p/"flux/factory/factory_desktop.py").is_file() and not other_project_runtime(source=p,executable=root)}
    expected.update({"-E -s -S -B "+k:v for k,v in list(expected.items())})
    report.update(check_flux_shortcut(data,desktop,approved,candidate,expected))
    if desktop is not None:return report
    # Refresh only a single exactly identified old FLUX cockpit, never a LABIEO-owned window.
    private_candidate=approved and "flux-python-" in str(candidate).lower()
    cfg={"worker":os.getpid(),"state":str(data),"candidate":str(candidate) if private_candidate else "",
         "args":[{"args":k,"work":str(v.parent)} for k,v in expected.items()],
         "scripts":[str(data/"run-factory.ps1"),str(data/"run-factory-isolated.ps1")]}
    import headless_runtime
    headless=headless_runtime.expected(data,exe)
    if headless:
        headless["runner_args"]=subprocess.list2cmdline(["-NoProfile","-ExecutionPolicy","Bypass","-File",headless["runner"]])
        cfg["headless"]=headless
    encoded=base64.b64encode(json.dumps(cfg).encode()).decode("ascii")
    ps=r'''
$ErrorActionPreference='Stop'
$cfg=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__CONFIG__')) | ConvertFrom-Json
__HEADLESS_GUARD__
function Kind([string]$p) {
 if (!$p) {return 'unknown'}
 if ($p -match '(?i)(^|[\\/ ])c?labieo(?=[_\\/ .-]|$)') {return 'labieo'}
 if ($p -match '(?i)(^|[\\/ ])riko(?=[_\\/ .-]|brain|industry|$)') {return 'riko'}
 if ($p -match '(?i)(^|[\\/ ])(flux[-_ ](?:titan|python)|LEVIF-SITE-3\.1-main|LEVIF-SITE-GITHUB)(?=[_\\/ .-]|$)') {return 'flux'}
 if ($p -match '(?i)[\\/](Python(3\d{2})?|Programs[\\/]Python|hostedtoolcache[\\/]windows[\\/]Python)[\\/]') {return 'system'}
 return 'other'
}
$out=@{cockpit=@();enrollment=@();terminal_default='unknown';parent_runner='unknown';cockpit_refresh='not_required'}
$foundCockpits=@()
try {
 $procs=Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe' OR Name='py.exe' OR Name='pyw.exe'" -OperationTimeoutSec 5 -ErrorAction Stop
 foreach ($p in $procs) {
  $line=[string]$p.CommandLine
  if ($line -match '(?i)[\\/]flux[\\/]factory[\\/]factory_desktop\.py(?:["\s]|$)') {
    $out.cockpit+=Kind $p.ExecutablePath
    foreach ($entry in $cfg.args) {if ($line.EndsWith([string]$entry.args,[StringComparison]::OrdinalIgnoreCase)) {$foundCockpits+=@{id=$p.ProcessId;category=(Kind $p.ExecutablePath);args=$entry.args;work=$entry.work};break}}
  }
  if ($line -match '(?i)[\\/]flux[\\/]factory[\\/]archive_key_windows\.py(?:["\s]|$)') {$out.enrollment+=Kind $p.ExecutablePath}
 }
 $out.cockpit=@($out.cockpit | Sort-Object -Unique)
 $out.enrollment=@($out.enrollment | Sort-Object -Unique)
 # One exact old FLUX GUI only; do not kill, do not reopen an existing new GUI.
 if (@($foundCockpits).Count -eq 1 -and $cfg.candidate -and $foundCockpits[0].category -in @('labieo','riko')) {
   $m=$foundCockpits[0];$gui=Get-Process -Id $m.id -ErrorAction Stop
   if ($gui.MainWindowTitle -eq 'FLUX TITAN - Factory' -and $gui.CloseMainWindow() -and $gui.WaitForExit(6000)) {
      $remaining=@(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -OperationTimeoutSec 3 -ErrorAction Stop | Where-Object {$_.CommandLine -match '(?i)[\\/]flux[\\/]factory[\\/]factory_desktop\.py(?:["\s]|$)'})
      if ($remaining.Count -eq 0) {$launchArgs=if(([string]$m.args).StartsWith('-E -s -S -B ')){$m.args}else{'-E -s -S -B '+$m.args}; Start-Process -FilePath $cfg.candidate -ArgumentList $launchArgs -WorkingDirectory $m.work; $out.cockpit_refresh='replaced_old_cockpit'} else {$out.cockpit_refresh='already_independent'}
   } else {$out.cockpit_refresh='deferred'}
 } elseif (@($foundCockpits).Count -gt 1) {$out.cockpit_refresh='ambiguous'}
} catch {$out.cockpit_refresh='deferred'}
# Identify actual ancestor, not a title or a guessed scheduled task.
try {
 $runnerPid=[int]$cfg.worker;$foreign=$false
 for($i=0;$i -lt 12 -and $runnerPid -gt 0;$i++){
  $q=Get-CimInstance Win32_Process -Filter "ProcessId=$runnerPid" -OperationTimeoutSec 3 -ErrorAction Stop
  if (!$q) {break}
  if ((Kind $q.ExecutablePath) -in @('labieo','riko')) {$foreign=$true}
  if ($q.Name -ieq 'powershell.exe') {
   foreach ($file in $cfg.scripts) {
    if (([string]$q.CommandLine).IndexOf($file,[StringComparison]::OrdinalIgnoreCase) -ge 0) {
     $task=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -TaskPath '\' -ErrorAction Stop
     if ($cfg.headless -and !$foreign -and ($file -ieq $cfg.headless.runner) -and (Test-FluxHeadlessAction $task $cfg.headless)) {
      $guiProc=Get-CimInstance Win32_Process -Filter ('ProcessId='+[int]$q.ParentProcessId) -OperationTimeoutSec 3 -ErrorAction Stop
      $psExe=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
      if ($q.ExecutablePath -ieq $psExe -and ([string]$q.CommandLine).EndsWith((' '+$cfg.headless.runner_args),[StringComparison]::OrdinalIgnoreCase) -and
          $guiProc -and $guiProc.ExecutablePath -ieq $cfg.headless.execute -and $guiProc.CreationDate -le $q.CreationDate -and
          ([string]$guiProc.CommandLine).EndsWith((' '+$cfg.headless.arguments),[StringComparison]::Ordinal)) {$out.parent_runner='headless_flux_task'}
     } elseif (@($task.Actions).Count -eq 1 -and ([IO.Path]::GetFileName([string]$task.Actions[0].Execute) -ieq 'powershell.exe') -and ([string]$task.Actions[0].Arguments).Contains($file)) {
      $out.parent_runner=if($foreign){'shared_flux_task'}else{'independent_flux_task'}
     }
    }
   }
   if ($out.parent_runner -ne 'unknown') {break}
  }
  $runnerPid=[int]$q.ParentProcessId
 }
} catch {}

try {
 foreach ($file in @((Join-Path $env:LOCALAPPDATA 'Microsoft\Windows Terminal\settings.json'),(Join-Path $env:LOCALAPPDATA 'Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json'))) {
  if (!(Test-Path -LiteralPath $file -PathType Leaf)) {continue}
  if ((Get-Item -LiteralPath $file).Length -gt 1024000) {continue}
  try {
   $settings=Get-Content -LiteralPath $file -Raw | ConvertFrom-Json
   $p=@($settings.profiles.list | Where-Object {$_.guid -eq $settings.defaultProfile}) | Select-Object -First 1
   if ($p) {$out.terminal_default=Kind (([string]$p.name)+' '+([string]$p.commandline)+' '+([string]$p.startingDirectory));break}
  } catch {}
 }
} catch {}
$out|ConvertTo-Json -Compress
'''.replace("__CONFIG__",encoded).replace("__HEADLESS_GUARD__",headless_runtime.PS_GUARD if headless else "")
    if headless:
        # Preserve native command-line bound; comments do not affect PowerShell control flow.
        ps='\n'.join(line for line in ps.splitlines() if not line.lstrip().startswith('#'))
    categories={"flux","system","labieo","riko","other","unknown"}
    try:
        system=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        if not system.is_file():return report
        env={k:os.environ[k] for k in ("SystemRoot","SystemDrive","WINDIR","LOCALAPPDATA","APPDATA","USERPROFILE","HOMEDRIVE","HOMEPATH","PROGRAMDATA","ProgramFiles","USERNAME","USERDOMAIN","PATH","PATHEXT","COMSPEC","TEMP","TMP") if k in os.environ}
        command=base64.b64encode(ps.encode("utf-16le")).decode("ascii")
        if len(command)>32000:return report
        proc=subprocess.run([str(system),"-NoProfile","-NonInteractive","-EncodedCommand",command],
            capture_output=True,text=True,timeout=12,check=True,env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        result=json.loads(proc.stdout)
        for k in ("cockpit","enrollment"):
            values=result.get(k)
            if isinstance(values,list):report[k]=sorted({v for v in values if isinstance(v,str) and v in categories})
        if result.get("terminal_default") in categories:report["terminal_default"]=result["terminal_default"]
        if result.get("parent_runner") in {"shared_flux_task","independent_flux_task","headless_flux_task","unknown"}:report["parent_runner"]=result["parent_runner"]
        if result.get("cockpit_refresh") in {"not_required","replaced_old_cockpit","already_independent","deferred","ambiguous"}:report["cockpit_refresh"]=result["cockpit_refresh"]
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):pass
    # Separate read-only probe: a LABIEO task with a 15-minute trigger may
    # explain periodic unrelated windows. Never modify or stop that task.
    periodic=r'''
$ErrorActionPreference='Stop'
$r=@{labieo_15m_tasks=0;labieo_15m_recent=$false;labieo_15m_install=$false;labieo_sync_present=$false;labieo_sync_enabled=$false;labieo_sync_console=$false;labieo_15m_console=$false}
foreach($task in @(Get-ScheduledTask)){
 $actions=@($task.Actions|ForEach-Object {"$($_.Execute) $($_.Arguments) $($_.WorkingDirectory)"})
 if ("$($task.TaskName) "+($actions -join ' ') -notmatch '(?i)c?labieo|labio') {continue}
 $console=@($task.Actions|Where-Object {[IO.Path]::GetFileName([string]$_.Execute) -match '(?i)^(python|py|powershell|cmd)\.exe$'}).Count -gt 0
 if ($task.TaskName -ieq 'LABIEO-Synchronisation') {
  $r.labieo_sync_present=$true
  if ($task.State -ne 'Disabled') {$r.labieo_sync_enabled=$true}
  if ($console) {$r.labieo_sync_console=$true}
 }
 if ($task.State -eq 'Disabled') {continue}
 $fifteen=$false
 foreach($trigger in @($task.Triggers)){
  if ($trigger.Enabled -eq $false -or !$trigger.Repetition) {continue}
  try {
   $interval=$trigger.Repetition.Interval
   $duration=if($interval -is [TimeSpan]){$interval}else{[Xml.XmlConvert]::ToTimeSpan([string]$interval)}
   if ($duration.TotalSeconds -eq 900) {$fifteen=$true}
  } catch {}
 }
 if ($fifteen) {
  $r.labieo_15m_tasks++
  if ($console) {$r.labieo_15m_console=$true}
  if ($task.TaskName -match '(?i)install') {$r.labieo_15m_install=$true}
  try{$info=Get-ScheduledTaskInfo -TaskName $task.TaskName -TaskPath $task.TaskPath
   $age=(Get-Date)-$info.LastRunTime
   if($age.TotalSeconds -ge 0 -and $age.TotalSeconds -le 180){$r.labieo_15m_recent=$true}
  }catch{}
 }
}
$r|ConvertTo-Json -Compress
'''
    try:
        cmd=base64.b64encode(periodic.encode("utf-16le")).decode("ascii")
        proc=subprocess.run([str(system),"-NoProfile","-NonInteractive","-EncodedCommand",cmd],
            capture_output=True,text=True,timeout=12,check=True,env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        values=json.loads(proc.stdout)
        if type(values.get("labieo_15m_tasks")) is int and 0<=values["labieo_15m_tasks"]<=100:
            report["labieo_15m_tasks"]=values["labieo_15m_tasks"];report["labieo_periodic_checked"]=True
        for k in ("labieo_15m_recent","labieo_15m_install","labieo_sync_present","labieo_sync_enabled","labieo_sync_console","labieo_15m_console"):
            if type(values.get(k)) is bool:report[k]=values[k]
    except (OSError,ValueError,TypeError,KeyError,UnboundLocalError,subprocess.SubprocessError):pass
    return report

def enroll_key_in_dashboard(data,read_secret,windows=None):
    """FLUX-only masked UI. Never opens Terminal, shells or another process."""
    if not (os.name=="nt" if windows is None else windows):raise OSError("Windows requis")
    if other_project_runtime():raise ValueError("Interpréteur ou source d’un autre projet")
    import importlib.util
    data=Path(data).resolve()
    script=Path(__file__).resolve().with_name("archive_key_windows.py")
    if not script.is_file() or not data.is_dir():raise OSError("Configuration locale indisponible")
    # Reject an unrelated data directory before asking for any secret.
    import sqlite3
    from contextlib import closing
    queue=data/"titan-queue.db"
    if not queue.is_file() or queue.is_symlink():raise ValueError("État FLUX TITAN introuvable")
    try:
        with closing(sqlite3.connect(queue.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"titan_tasks","innovation_needs"}.issubset(tables):raise ValueError("État FLUX TITAN introuvable")
    except sqlite3.Error as exc:raise ValueError("État FLUX TITAN indisponible") from exc
    # Load the exact sibling FLUX source; no project lookup through PATH or cwd.
    spec=importlib.util.spec_from_file_location("_flux_titan_archive_key_local",script)
    if spec is None or spec.loader is None:raise OSError("Configuration locale indisponible")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    checkout=script.parents[2]
    module.enrollment_context(data,checkout)
    key=read_secret("Clé 256 bits (hex) depuis ton coffre hors PC :")
    if key is None:return "cancelled"
    try:
        recovered=read_secret("Relis la même clé depuis sa sauvegarde hors PC :")
        if recovered is None:return "cancelled"
        try:return module.stage_enable_confirmed(data,checkout,key,recovered)
        finally:del recovered
    finally:del key

def normalize_key_input(value):
    """Accept an exact 256-bit hex key, possibly surrounded by whitespace."""
    if not isinstance(value,str):return None
    import re
    value=value.strip()
    return value if re.fullmatch(r"[0-9a-fA-F]{64}",value) else None

def ask_key_masked(parent,prompt):
    """Local clipboard access only on an explicit paste; no child process or logging."""
    import tkinter as tk
    from tkinter import ttk, simpledialog
    class MaskedKeyDialog(simpledialog.Dialog):
        def body(self,master):
            ttk.Label(master,text=prompt,wraplength=430).pack(fill="x",pady=(4,8))
            self.entry=tk.Entry(master,show="*",width=58,exportselection=False)
            self.entry.pack(fill="x",pady=4)
            self.feedback=ttk.Label(master,text="64 caractères hexadécimaux · Ctrl+V ou clic droit → Coller. Le contenu reste masqué.",wraplength=430)
            self.feedback.pack(fill="x",pady=4)
            # Native paste event plus explicit Windows bindings; right click
            # opens the usual Paste menu, without a separate button.
            for event_name in ("<<Paste>>","<Control-v>","<Control-V>","<Shift-Insert>"):
                self.entry.bind(event_name,self.paste_key)
                self.bind(event_name,self.paste_key)
            # The modal owns focus after it becomes visible.
            self.bind("<Map>",lambda event:self.after_idle(self.entry.focus_set) if event.widget is self else None,add="+")
            self.paste_menu=tk.Menu(self.entry,tearoff=False)
            self.paste_menu.add_command(label="Coller",command=self.paste_key)
            self.entry.bind("<Button-3>",lambda e:self.paste_menu.tk_popup(e.x_root,e.y_root))
            return self.entry
        def paste_key(self,event=None):
            try:value=normalize_key_input(self.clipboard_get())
            except tk.TclError:value=None
            if value is None:
                self.feedback.configure(text="Presse-papiers vide ou clé incorrecte. Copie les 64 caractères depuis ton coffre.")
                return "break"
            self.entry.delete(0,tk.END)
            self.entry.insert(0,value)
            self.feedback.configure(text="64 caractères reçus. La clé reste masquée.")
            self.entry.focus_set()
            return "break"
        def buttonbox(self):
            bar=ttk.Frame(self)
            ttk.Button(bar,text="Valider",command=self.ok).pack(side="left",padx=6,pady=6)
            ttk.Button(bar,text="Annuler",command=self.cancel).pack(side="left",padx=6,pady=6)
            self.bind("<Return>",self.ok);self.bind("<Escape>",self.cancel)
            bar.pack()
        def validate(self):
            if normalize_key_input(self.entry.get()) is None:
                self.feedback.configure(text="La clé doit comporter exactement 64 caractères hexadécimaux.")
                return False
            return True
        def apply(self):
            self.result=normalize_key_input(self.entry.get())
            self.entry.delete(0,tk.END)
        def cancel(self,event=None):
            if hasattr(self,"entry"):
                try:self.entry.delete(0,tk.END)
                except tk.TclError:pass
            super().cancel(event)
    return MaskedKeyDialog(parent,"FLUX TITAN — Chiffrement local").result

_START_FACTORY_PS = r"""
$ErrorActionPreference='Stop'
try {
 $cfg=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:FLUX_OPERATOR_START))|ConvertFrom-Json
 $task=Get-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -TaskPath '\' -ErrorAction SilentlyContinue
 if (!$task) {Write-Output 'task_missing';exit 0}
 if (@($task).Count -ne 1 -or @($task.Actions).Count -notin @(1,2) -or [string]$task.Settings.MultipleInstances -ne 'IgnoreNew') {Write-Output 'task_identity_mismatch';exit 0}
 $me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
 $u=[string]$task.Principal.UserId; $sid=if($u -match '^S-1-'){$u}else{([System.Security.Principal.NTAccount]::new($u)).Translate([System.Security.Principal.SecurityIdentifier]).Value}
 if ($me -ne $sid) {Write-Output 'task_identity_mismatch';exit 0}
 $a=$task.Actions[0];$runner=$null
 if ($cfg.strict -and ([string]$task.Principal.LogonType -ne 'Interactive' -or ![string]::IsNullOrWhiteSpace([string]$a.WorkingDirectory))) {Write-Output 'task_identity_mismatch';exit 0}
 if ($cfg.headless -and (Test-FluxHeadlessAction $task $cfg.headless)) {$runner=$cfg.headless.runner}
 elseif (@($task.Actions).Count -eq 1 -and [IO.Path]::GetFileName($a.Execute) -ieq 'powershell.exe') {
  if ($cfg.strict -and [string]$a.Execute -ine 'powershell.exe' -and [string]$a.Execute -ine (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe')) {Write-Output 'task_identity_mismatch';exit 0}
  foreach($file in $cfg.scripts){
   if (([string]$a.Arguments).Trim() -ieq ('-NoProfile -ExecutionPolicy Bypass -File "'+$file+'"')){$runner=$file;break}
  }
 }
 if (!$runner -or !(Test-Path -LiteralPath $runner -PathType Leaf)) {Write-Output 'task_identity_mismatch';exit 0}
 if ($cfg.strict) {
  $item=Get-Item -LiteralPath $runner -ErrorAction Stop
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint -or $item.FullName -ine $runner -or $item.Length -gt 65536) {Write-Output 'runner_unverified';exit 0}
  $dir=$item.Directory
  while($dir){if($dir.Attributes -band [IO.FileAttributes]::ReparsePoint){Write-Output 'runner_unverified';exit 0};$dir=$dir.Parent}
  $receipt=@($cfg.runner_hashes|Where-Object {$_.path -ieq $runner})
  if ($receipt.Count -ne 1) {Write-Output 'runner_unverified';exit 0}
  $stream=[IO.File]::Open($runner,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
  try {$sha=[Security.Cryptography.SHA256]::Create();try{$actual=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}}finally{$stream.Dispose()}
  if ($actual -ine $receipt[0].sha256) {Write-Output 'runner_unverified';exit 0}
 }
 if ($task.State -eq 'Running') {Write-Output 'already_running';exit 0}
 if ($task.State -ne 'Ready') {Write-Output 'task_not_ready';exit 0}
 if (!(Get-Content -LiteralPath $runner -Raw).Contains("& '"+$cfg.exe.Replace("'","''")+"' -E -s -S -B")) {Write-Output 'runner_unverified';exit 0}
 $workers=Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe' OR Name='py.exe' OR Name='pyw.exe'" -OperationTimeoutSec 5 -ErrorAction Stop
 if (@($workers|Where-Object {$_.CommandLine -match '(?i)[\\/]flux[\\/]factory[\\/](factory|isolated_cycle)\.py(?:["\s]|$)'}).Count -gt 0){Write-Output 'worker_present';exit 0}
 try {$lock=[IO.File]::Open((Join-Path $cfg.data 'runner.lock'),'OpenOrCreate','ReadWrite','None');$lock.Dispose()}
 catch {Write-Output 'runner_busy';exit 0}
 # The scheduler and runner lock prevent concurrent starts even if state changes here.
 Start-ScheduledTask -InputObject $task -ErrorAction Stop
 Write-Output 'start_requested'
} catch {Write-Output 'scheduler_error'}
"""

def start_registered_factory(data,strict=False):
    """Start only the existing exact, independently configured FLUX task."""
    if os.name!="nt":return "not_windows"
    if other_project_runtime() or other_project_runtime(source=data) or runtime_category(sys.executable)!="flux":return "runtime_unverified"
    data=Path(data).resolve();exe=Path(sys.executable).resolve().with_name("python.exe")
    if not exe.is_file() or "flux-python-" not in str(exe).lower():return "runtime_unverified"
    scripts=[]
    runner_hashes=[]
    import hashlib
    for name in ("run-factory.ps1","run-factory-isolated.ps1"):
        path=data/name
        try:
            if path.is_symlink() or path.resolve()!=path or not path.is_file() or path.stat().st_size>65536:continue
            content=path.read_bytes();raw=content.decode("utf-8-sig")
            if "$env:FLUX_TITAN_DATA = "+ps_quote(data) in raw and "runner.lock" in raw and "& "+ps_quote(exe)+" -E -s -S -B" in raw:
                scripts.append(str(path))
                runner_hashes.append({"path":str(path),"sha256":hashlib.sha256(content).hexdigest()})
        except (OSError,ValueError):continue
    if not scripts:return "runner_unverified"
    import python_runtime
    env=python_runtime.clean_environment(True)
    import headless_runtime
    headless=headless_runtime.expected(data,exe)
    if strict:
        # Legacy START may delegate only to the exact previously qualified
        # main runner (or headless receipt), not a fragment-matching script.
        proof=python_runtime.cadence_candidate(data,exe)
        allowed=str(proof[0]) if proof else (headless["runner"] if headless else None)
        expected_hash=proof[1] if proof else (headless["runner_sha"] if headless else None)
        runner_hashes=[row for row in runner_hashes if row["path"]==allowed and row["sha256"]==expected_hash]
        scripts=[row["path"] for row in runner_hashes]
        if not scripts:return "runner_unverified"
    cfg={"data":str(data),"scripts":scripts,"exe":str(exe)}
    if strict:cfg.update(strict=True,runner_hashes=runner_hashes)
    if headless:cfg["headless"]=headless
    env["FLUX_OPERATOR_START"]=base64.b64encode(json.dumps(cfg).encode()).decode("ascii")
    system=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        proc=subprocess.run([str(system),"-NoProfile","-NonInteractive","-Command",(headless_runtime.PS_GUARD+_START_FACTORY_PS if headless else _START_FACTORY_PS)],env=env,capture_output=True,text=True,timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        result=proc.stdout.strip()
        return result if proc.returncode==0 and result in {"task_missing","task_identity_mismatch","already_running","task_not_ready","runner_unverified","worker_present","runner_busy","start_requested","scheduler_error"} else "scheduler_error"
    except (OSError,subprocess.SubprocessError):return "scheduler_error"

def operator_pause(data):
    settings=control_api.load(data)
    if settings.get("invalid"):return "configuration_invalid"
    if not settings["paused"]:
        settings["paused"]=True;control_api.save(data,settings)
    return "pause_requested"

def operator_resume(data):
    settings=control_api.load(data)
    if settings.get("invalid"):return "configuration_invalid"
    if settings["paused"]:
        settings["paused"]=False;control_api.save(data,settings)
    return start_registered_factory(data)

def operator_diagnostic(data):
    reports=snapshot(data);health,detail=runner_health(reports.get("runner-status"))
    cycle=mapping(reports.get("integrated-cycle"));sale=mapping(reports.get("sales-status"));tests=mapping(reports.get("titan-selftest"))
    resources=control_api.resource_snapshot(data)
    return "\n".join((
        "Interpréteur FLUX : "+runtime_category(sys.executable),
        "Rapports lisibles : "+str(sum(x is not None for x in reports.values()))+"/"+str(len(REPORTS)),
        "Superviseur : "+health+" — "+detail,
        "Cycle : "+str(cycle.get("phase","non confirmé")),
        "Autotests : "+str(tests.get("status","non confirmé")),
        "Chiffrement : "+str(mapping(sale.get("encrypted_staging")).get("status","non confirmé")),
        "Publication : "+str(mapping(reports.get("publication-status")).get("status","non confirmée")),
        "Disque libre : "+f"{resources['disk_free_bytes']/1024**3:.1f} Gio",
        "Ollama FLUX 11435 : "+("port ouvert (modèle non vérifié)" if control_api._flux_ollama_port_open() else "port indisponible"),
        "Vérification locale en lecture seule. Aucun produit déclaré qualifié."
    ))

def launch(data):
    # Tk objects from a previous window must be collected on the GUI thread,
    # never during a report worker's allocation-triggered garbage collection.
    import gc
    gc.collect()
    try:
        _launch(data)
    finally:
        gc.collect()

def _launch(data):
    import tkinter as tk
    from tkinter import ttk, messagebox
    data = Path(data).resolve()
    root = tk.Tk()
    root.title(NAME)
    pending_callbacks=set()
    def post(delay,callback):
        ident=None
        def call():
            pending_callbacks.discard(ident)
            callback()
        ident=root.after(delay,call)
        pending_callbacks.add(ident)
        return ident
    def clear_callbacks(event):
        if event.widget is not root:return
        for ident in list(pending_callbacks):
            try:root.after_cancel(ident)
            except tk.TclError:pass
        pending_callbacks.clear()
    root.bind("<Destroy>",clear_callbacks,add="+")
    root.geometry("1050x700")
    root.minsize(760, 500)
    if os.name=="nt":root.state("zoomed")
    bg, panel, fg, muted, accent = "#11151b", "#1c232d", "#f0f3f7", "#a9b5c3", "#f4ce48"
    root.configure(bg=bg)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), background=bg, foreground=fg)
    style.configure("TNotebook", background=bg, borderwidth=0)
    style.configure("TNotebook.Tab", padding=(18, 9), background=panel, foreground=fg)
    style.map("TNotebook.Tab", background=[("selected", accent)], foreground=[("selected", bg)])
    style.configure("Treeview", background=panel, fieldbackground=panel, foreground=fg, rowheight=29)
    style.configure("Treeview.Heading", background="#303a48", foreground=fg)
    style.configure("TButton", padding=8, background=panel, foreground=fg)
    style.configure("TEntry", fieldbackground=panel, foreground=fg)
    header = tk.Frame(root, bg=bg)
    header.pack(fill="x", padx=22, pady=(18, 8))
    tk.Label(header, text="FLUX TITAN", font=("Segoe UI", 24, "bold"), fg=accent, bg=bg).pack(side="left")
    tk.Label(header, text="  /  FACTORY", font=("Segoe UI", 16), fg=fg, bg=bg).pack(side="left")
    tk.Label(header, text="PILOTAGE LOCAL · COMMANDES", fg=muted, bg=bg).pack(side="right")
    status = tk.StringVar(value="Lecture des rapports…")
    tk.Label(root, textvariable=status, anchor="w", fg=muted, bg=bg, wraplength=950).pack(fill="x", padx=24)
    identity=("⚠ Interpréteur/source d’un autre projet — chiffrement verrouillé" if other_project_runtime() else "Identité locale FLUX TITAN")
    tk.Label(root,text=f"{identity} · Python : {Path(sys.executable).resolve()} · Source : {Path(__file__).resolve().parent}",
             anchor="w",justify="left",wraplength=1050,fg=muted,bg=bg).pack(fill="x",padx=24)
    tools = ttk.Frame(root)
    tools.pack(fill="x", padx=20, pady=10)
    def open_folder(path):
        try:
            if not path.is_dir():
                raise FileNotFoundError(str(path))
            os.startfile(str(path))
        except (OSError, AttributeError):
            messagebox.showwarning(NAME, "Dossier indisponible : " + str(path))
    # Main operational commands, separate from the advanced configuration tab.
    import queue, threading
    workers=[]
    def start_worker(job,name):
        workers[:]=[w for w in workers if w.is_alive()]
        worker=threading.Thread(target=job,daemon=True,name=name)
        workers.append(worker);worker.start()
    operation_result=queue.Queue(maxsize=1)
    operation_busy=False
    operation_feedback=tk.StringVar(value="Commandes : pause coopérative, démarrage du lanceur FLUX vérifié.")
    main_commands=tk.Frame(root,bg=bg)
    main_commands.pack(fill="x",padx=20,pady=(0,5),before=tools)
    def pause_now():
        try:
            result=operator_pause(data)
            operation_feedback.set("Pause demandée. Le lot actif se termine sans interruption." if result=="pause_requested" else "Configuration invalide : usine déjà protégée par la pause.")
        except (OSError,ValueError):
            operation_feedback.set("Impossible d’enregistrer la pause ; vérifier le dossier de données.")
    replies={
        "start_requested":"Démarrage demandé au planificateur FLUX. Attendre le prochain rapport moteur.",
        "already_running":"Lanceur FLUX déjà actif. Reprise autorisée, attendre la prise en compte.",
        "worker_present":"Un moteur FLUX est déjà présent. Aucun doublon lancé.",
        "runner_busy":"Lanceur verrouillé : aucun démarrage concurrent.",
        "task_missing":"Tâche FLUX absente ; aucune tâche créée.",
        "task_not_ready":"Tâche FLUX indisponible ; aucun démarrage forcé.",
        "task_identity_mismatch":"Identité de la tâche FLUX non conforme : démarrage refusé.",
        "runner_unverified":"Lanceur indépendant non vérifié : démarrage refusé.",
        "runtime_unverified":"Interpréteur FLUX non vérifié : démarrage refusé.",
        "scheduler_error":"Planificateur inaccessible ; aucun démarrage confirmé.",
        "configuration_invalid":"Configuration invalide. Corriger les réglages avant la reprise.",
        "not_windows":"Démarrage automatique disponible sur Windows."
    }
    def run_operator(label,action,show_details=False):
        nonlocal operation_busy
        if operation_busy:return
        operation_busy=True
        operation_feedback.set(label+" en cours…")
        def job():
            try:operation_result.put((True,action()))
            except Exception:operation_result.put((False,None))
        def finish():
            nonlocal operation_busy
            try:ok,value=operation_result.get_nowait()
            except queue.Empty:
                post(100,finish);return
            operation_busy=False
            if not ok:
                operation_feedback.set(label+" : vérification indisponible, aucune réussite annoncée.")
            elif show_details:
                operation_feedback.set(label+" terminé. Consulte le résultat.")
                messagebox.showinfo(NAME,str(value),parent=root)
            else:operation_feedback.set(replies.get(value,str(value)))
        start_worker(job,"FLUX-operator")
        post(100,finish)
    def repair_shortcut():
        if other_project_runtime() or runtime_category(sys.executable)!="flux":return "Raccourci : identité FLUX non vérifiée."
        folder=native_desktop_folder()
        created=install_shortcut(data,desktop=folder)
        report=runtime_isolation_check(data,desktop=folder)
        return "Raccourci FLUX : "+str(created)+" / "+str(report.get("repair","non confirmé"))+" · cible "+str(report.get("shortcut","inconnue"))
    def recover_ollama():
        value=control_api.recover_local_ollama(data,control_api.load(data))
        return "Ollama FLUX 11435 : "+str(value.get("status","non confirmé"))+" (le port ouvert ne prouve pas une génération)."
    for label,colour,callback in (
        ("OUVRIR",panel,lambda:open_folder(data)),
        ("PAUSE","#a95b25",pause_now),
        ("DÉMARRER / REPRENDRE","#26734d",lambda:run_operator("Démarrage / reprise",lambda:operator_resume(data)))):
        tk.Button(main_commands,text=label,command=callback,bg=colour,fg=fg,activebackground=accent,activeforeground=bg,
                  relief="flat",font=("Segoe UI",13,"bold"),padx=14,pady=12).pack(side="left",padx=4,expand=True,fill="x")
    tk.Label(root,textvariable=operation_feedback,fg=muted,bg=bg,wraplength=1050,anchor="w").pack(fill="x",padx=24,before=tools)
    maintenance=ttk.Frame(root)
    maintenance.pack(fill="x",padx=20,pady=(0,4),before=tools)
    ttk.Button(maintenance,text="Vérifier",command=lambda:run_operator("Diagnostic",lambda:operator_diagnostic(data),True)).pack(side="left",padx=3)
    ttk.Button(maintenance,text="Raccourci",command=lambda:run_operator("Réparation du raccourci FLUX",repair_shortcut)).pack(side="left",padx=3)
    ttk.Button(maintenance,text="Ollama",command=lambda:run_operator("Récupération Ollama FLUX",recover_ollama)).pack(side="left",padx=3)
    ttk.Button(tools, text="Archives ZIP", command=lambda: open_folder(data/"output")).pack(side="left", padx=3)
    ttk.Button(tools, text="Données locales", command=lambda: open_folder(data)).pack(side="left", padx=3)
    ttk.Button(tools, text="Prototypes privés", command=lambda: open_folder(data/"experimental")).pack(side="left", padx=3)
    def configure_encryption():
        if other_project_runtime():
            messagebox.showwarning(NAME,"Chiffrement verrouillé : l’interpréteur actuel appartient à un autre projet. Ne saisis aucune clé. Vérifie le chemin Python affiché dans TITAN.",parent=root)
            return
        if not messagebox.askyesno(NAME,"Configurer le chiffrement local ? Préparez une clé 256 bits et sa sauvegarde hors du PC. Ne transmettez jamais cette clé par message. TITAN continue de fonctionner."):
            return
        try:
            result=enroll_key_in_dashboard(data,lambda prompt:ask_key_masked(root,prompt))
            if result=="pending_enrollment":
                messagebox.showinfo(NAME,"Clé scellée localement. Activation au prochain cycle TITAN. Aucun transfert ni paiement.",parent=root)
        except (OSError,ValueError,TypeError):
            messagebox.showwarning(NAME,"Configuration refusée ou indisponible. Vérifie la clé et sa sauvegarde. Aucun remplacement de clé.",parent=root)
    ttk.Button(tools, text="Chiffrement local", command=configure_encryption).pack(side="left", padx=3)
    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=20, pady=(0, 10))
    overview, stages, catalog, controls, qualification, commerce = (ttk.Frame(notebook, padding=10) for _ in range(6))
    for page, title in ((overview,"Vue générale"),(controls,"Commandes"),(stages,"Activité"),(catalog,"Catalogue local"),(qualification,"Qualification"),(commerce,"Stock / commerce")):
        notebook.add(page, text=title)
    command_state=tk.StringVar()
    command_feedback=tk.StringVar()
    ttk.Label(controls,textvariable=command_state,wraplength=900).pack(fill="x")
    toggles=ttk.Frame(controls)
    toggles.pack(fill="x",pady=4)
    module_vars={key:tk.BooleanVar() for key in control_api.MODULES}
    for i,(key,label) in enumerate(control_api.MODULES.items()):
        ttk.Checkbutton(toggles,text=label,variable=module_vars[key]).grid(row=i//3,column=i%3,sticky="w",padx=5,pady=2)
    limits=ttk.Frame(controls)
    limits.pack(fill="x",pady=5)
    limit_vars={key:tk.StringVar() for key in control_api.LIMITS}
    for i,(key,label) in enumerate((("batch","Lot TITAN"),("workers","Parallélisme"),("prototypes","Prototypes"),("proposals","Propositions IA"))):
        ttk.Label(limits,text=label).grid(row=0,column=i,padx=4)
        low,high,_=control_api.LIMITS[key]
        ttk.Spinbox(limits,from_=low,to=high,textvariable=limit_vars[key],width=8).grid(row=1,column=i,padx=4)
    ollama=tk.StringVar()
    ttk.Label(limits,text="Ollama FLUX").grid(row=0,column=4,padx=4)
    ttk.Combobox(limits,textvariable=ollama,values=("auto","on","off"),state="readonly",width=8).grid(row=1,column=4,padx=4)
    def reload_controls():
        c=control_api.load(data)
        for key,var in module_vars.items():var.set(c["modules"][key])
        for key,var in limit_vars.items():var.set(str(c[key]))
        ollama.set(c["ollama"])
        command_feedback.set("Configuration invalide : production en pause. Corriger puis enregistrer." if c.get("invalid") else "Réglages chargés. Enregistrer pour appliquer.")
    def save_controls(paused=None,only_pause=False):
        try:
            c=control_api.load(data)
            if only_pause and c.get("invalid") and paused is False:
                raise ValueError("Configuration invalide : enregistrer les réglages corrigés avant la reprise.")
            if not only_pause:
                c["modules"]={k:v.get() for k,v in module_vars.items()}
                c.update({k:int(v.get()) for k,v in limit_vars.items()})
                c["ollama"]=ollama.get()
            if paused is not None:c["paused"]=paused
            control_api.save(data,c)
            command_feedback.set("Commande enregistrée. Prise en compte à la prochaine étape ou au prochain lot.")
        except (OSError,ValueError) as e:
            messagebox.showwarning(NAME,str(e))
    def select_all(value):
        for var in module_vars.values():var.set(value)
    buttons=ttk.Frame(controls)
    buttons.pack(fill="x",pady=4)
    ttk.Button(buttons,text="Pause globale",command=lambda:save_controls(True,True)).pack(side="left",padx=2)
    ttk.Button(buttons,text="Reprendre",command=lambda:save_controls(False,True)).pack(side="left",padx=2)
    ttk.Button(buttons,text="Enregistrer",command=save_controls).pack(side="left",padx=2)
    ttk.Button(buttons,text="Tout cocher",command=lambda:select_all(True)).pack(side="left",padx=2)
    ttk.Button(buttons,text="Tout décocher",command=lambda:select_all(False)).pack(side="left",padx=2)
    ttk.Button(buttons,text="Recharger",command=reload_controls).pack(side="left",padx=2)
    ttk.Label(controls,textvariable=command_feedback,wraplength=900).pack(fill="x",pady=3)
    ttk.Label(controls,text="Pause coopérative : les lots déjà lancés se terminent. Les contrôles de sécurité restent obligatoires. Stripe non pilotable.",wraplength=900).pack(fill="x")
    reload_controls()
    values = {}
    cards = (("archives","Archives uniques"),("manufactured","Nouveaux produits fabriqués"),
             ("functional","Candidats fonctionnels"),("approved","Conceptions approuvées"),
             ("experimental","Prototypes vérifiés"),("commercial","Qualifiés commercialement"),
             ("tests","Autotests"),("disk","Espace libre"))
    for i,(key,title) in enumerate(cards):
        cell=tk.Frame(overview,bg=panel,padx=15,pady=13)
        cell.grid(row=i//2,column=i%2,sticky="nsew",padx=5,pady=5)
        tk.Label(cell,text=title,bg=panel,fg=muted,font=("Segoe UI",10)).pack(anchor="w")
        values[key]=tk.StringVar(value="—")
        tk.Label(cell,textvariable=values[key],bg=panel,fg=accent if key=="manufactured" else fg,font=("Segoe UI",22,"bold")).pack(anchor="w")
    for col in range(2):overview.columnconfigure(col,weight=1)
    for row in range(4):overview.rowconfigure(row,weight=1)
    detail=tk.StringVar()
    tk.Label(overview,textvariable=detail,bg=bg,fg=muted,justify="left",anchor="w",wraplength=900).grid(row=4,column=0,columnspan=2,sticky="ew",pady=8)
    def table(parent, columns, widths):
        frame=ttk.Frame(parent)
        frame.pack(fill="both",expand=True)
        tree=ttk.Treeview(frame,columns=columns,show="headings")
        bar=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
        hbar=ttk.Scrollbar(frame,orient="horizontal",command=tree.xview)
        tree.configure(yscrollcommand=bar.set,xscrollcommand=hbar.set)
        hbar.pack(side="bottom",fill="x")
        for col,width in zip(columns,widths):
            tree.heading(col,text=col)
            tree.column(col,width=width,anchor="w")
        tree.pack(side="left",fill="both",expand=True)
        bar.pack(side="right",fill="y")
        return tree
    commerce_info=tk.StringVar(value="Rapports commerciaux en attente")
    commerce_site=tk.StringVar(value="Synchronisation serveur non confirmée")
    ttk.Label(commerce,textvariable=commerce_info,wraplength=1050,justify="left").pack(fill="x",pady=(0,5))
    ttk.Label(commerce,textvariable=commerce_site,wraplength=1050,justify="left").pack(fill="x",pady=(0,5))
    commerce_actions=ttk.Frame(commerce);commerce_actions.pack(fill="x",pady=4)
    def open_site(label):
        import webbrowser
        if not webbrowser.open(SITE_URLS[label]):
            messagebox.showwarning(NAME,"Impossible d’ouvrir la page FLUX.",parent=root)
    ttk.Button(commerce_actions,text="Site FLUX",command=lambda:open_site("Accueil FLUX")).pack(side="left",padx=2)
    ttk.Button(commerce_actions,text="Catalogue public",command=lambda:open_site("Catalogue public")).pack(side="left",padx=2)
    ttk.Button(commerce_actions,text="Vérifier le site",command=lambda:run_operator("Disponibilité du site",check_public_site,True)).pack(side="left",padx=2)
    ttk.Button(commerce_actions,text="Réglages publication",command=lambda:notebook.select(controls)).pack(side="left",padx=2)
    ttk.Button(commerce_actions,text="Qualification",command=lambda:notebook.select(qualification)).pack(side="left",padx=2)
    pub_controls=ttk.Frame(commerce);pub_controls.pack(fill="x",pady=3)
    pub_feedback=tk.StringVar()
    def change_publication(enabled):
        try:
            result=set_publication_enabled(data,enabled)
            pub_feedback.set(result)
            if not result.startswith("Configuration invalide"):module_vars["publication"].set(enabled)
        except (OSError,ValueError):
            pub_feedback.set("Réglage non enregistré : vérifier la configuration.")
    def open_private_objects():
        try:
            private,_=control_api.private_staging_root(data,HERE.parents[1])
            objects=private/"objects"
            if objects.resolve()!=objects:raise ValueError("unsafe path")
            open_folder(objects)
        except (OSError,ValueError):messagebox.showwarning(NAME,"Stock privé indisponible.",parent=root)
    ttk.Button(pub_controls,text="Suspendre publication",command=lambda:change_publication(False)).pack(side="left",padx=2)
    ttk.Button(pub_controls,text="Reprendre publication",command=lambda:change_publication(True)).pack(side="left",padx=2)
    ttk.Button(pub_controls,text="ZIP privés",command=open_private_objects).pack(side="left",padx=2)
    ttk.Label(commerce,textvariable=pub_feedback,wraplength=1050).pack(fill="x")
    ttk.Label(commerce,text="Le stock privé, les fiches publiques et les produits vendables sont distincts. Aucune activation Stripe ici.",wraplength=1050).pack(fill="x")
    stock_bar=ttk.Frame(commerce);stock_bar.pack(fill="x",pady=4)
    stock_query=tk.StringVar();stock_family=tk.StringVar(value="Tous")
    ttk.Label(stock_bar,text="Stock (SKU, nom, empreinte)").pack(side="left",padx=2)
    ttk.Entry(stock_bar,textvariable=stock_query,width=35).pack(side="left",padx=2)
    ttk.Combobox(stock_bar,textvariable=stock_family,values=("Tous","Python","Make","Web","Application","Non classé"),state="readonly",width=14).pack(side="left",padx=2)
    stock_tree=table(commerce,("SKU","Produit","Format","Stock privé rapporté","Export local","SHA-256 (début)"),(235,240,100,170,170,130))
    stock_info=tk.StringVar()
    ttk.Label(commerce,textvariable=stock_info).pack(anchor="w",pady=(3,0))
    stage_tree=table(stages,("Étape","État rapporté","Détail"),(270,170,380))
    search=tk.StringVar()
    ttk.Entry(catalog,textvariable=search).pack(fill="x",pady=(0,6))
    tk.Label(catalog,text="Filtrer par référence ou statut",fg=muted,bg=bg).pack(anchor="w")
    cat_tree=table(catalog,("Référence","Statut","Variantes"),(430,320,90))
    cat_info=tk.StringVar()
    tk.Label(catalog,textvariable=cat_info,fg=muted,bg=bg).pack(anchor="w")
    qual_info=tk.StringVar()
    ttk.Label(qualification,textvariable=qual_info,wraplength=900).pack(fill="x")
    qual_tools=ttk.Frame(qualification)
    qual_tools.pack(fill="x",pady=4)
    qual_filter=tk.StringVar(value="Toutes")
    qual_query=tk.StringVar()
    ttk.Combobox(qual_tools,textvariable=qual_filter,values=("Toutes","Métier","Interface Windows","Technique"),state="readonly",width=20).pack(side="left",padx=3)
    ttk.Entry(qual_tools,textvariable=qual_query,width=35).pack(side="left",padx=3)
    qual_tree=table(qualification,("Référence","Statut","Contrôles restants"),(330,200,390))
    current={}
    def render_stock(*_):
        selection=stock_tree.selection()
        previous=stock_tree.item(selection[0],"values") if selection else ()
        stock_tree.delete(*stock_tree.get_children())
        rows,total=stock_rows(current,stock_query.get(),stock_family.get())
        for row in rows:
            ident=stock_tree.insert("","end",values=row)
            if previous and row[0]==previous[0] and row[-1]==previous[-1]:stock_tree.selection_set(ident)
        stock_info.set(f"{len(rows)} / {total} archives filtrées (rapport local ; pas une preuve de vente)" if current.get("catalog-candidates") else "Inventaire non disponible ou supérieur à la limite de lecture.")
    stock_query.trace_add("write",render_stock);stock_family.trace_add("write",render_stock)
    qual_rows={}
    def render_qualification(*_):
        selected=qual_tree.selection()
        previous=qual_rows.get(selected[0],{}).get("sku") if selected else None
        qual_tree.delete(*qual_tree.get_children())
        qual_rows.clear()
        q=mapping(current.get("qualification-queue"))
        items=q.get("items",[])
        if not isinstance(items,list):items=[]
        wanted={"Métier":"business_review","Interface Windows":"gui_review","Technique":"technical_review"}.get(qual_filter.get())
        matches=[]
        for item in items:
            if not isinstance(item,dict):continue
            if wanted and item.get("review_priority")!=wanted:continue
            if qual_query.get().strip().casefold() not in str(item.get("sku","")).casefold():continue
            matches.append(item)
        for item in matches[:1000]:
            checks=item.get("pending_checks",[])
            row=qual_tree.insert("","end",values=(item.get("sku",""),item.get("status",""),", ".join(map(str,checks)) if isinstance(checks,list) else "—"))
            qual_rows[row]=item
            if item.get("sku")==previous:qual_tree.selection_set(row)
        counts=mapping(q.get("counts"))
        qual_info.set(f"{min(1000,len(matches))} / {len(matches)} résultats · Métier : {counts.get('business_review','—')} · Interface : {counts.get('gui_review','—')} · Technique : {counts.get('technical_review','—')} · Aucune approbation automatique" if q else "File de qualification indisponible")
    def show_evidence():
        selected=qual_tree.selection()
        item=qual_rows.get(selected[0]) if selected else None
        if not item:
            messagebox.showinfo(NAME,"Sélectionner une référence.")
            return
        window=tk.Toplevel(root)
        window.title("Dossier technique — "+str(item.get("sku","")))
        window.geometry("760x550")
        body=tk.Text(window,wrap="word",bg=panel,fg=fg)
        bar=ttk.Scrollbar(window,command=body.yview)
        bar.pack(side="right",fill="y")
        body.configure(yscrollcommand=bar.set)
        body.pack(fill="both",expand=True,padx=10,pady=10)
        body.insert("1.0","Preuves techniques locales. Les contrôles métier, licence, confidentialité, documentation et livraison restent à valider.\n\n"+json.dumps(item,ensure_ascii=False,indent=2))
        body.configure(state="disabled")
    ttk.Button(qual_tools,text="Dossier technique",command=show_evidence).pack(side="left",padx=3)
    ttk.Button(qual_tools,text="Dossier des rapports",command=lambda:open_folder(data)).pack(side="left",padx=3)
    qual_filter.trace_add("write",render_qualification)
    qual_query.trace_add("write",render_qualification)
    qual_tree.bind("<Double-1>",lambda event:show_evidence())
    def render_catalog(*_):
        cat_tree.delete(*cat_tree.get_children())
        report=mapping(current.get("catalog-candidates"))
        products=report.get("products",[])
        if not isinstance(products,list):products=[]
        query=search.get().casefold().strip()
        matches=[]
        for product in products:
            if not isinstance(product,dict):continue
            sku=str(product.get("sku",""))
            state=str(product.get("status",""))
            if query not in (sku+" "+state).casefold():continue
            variants=product.get("variants",[])
            matches.append((sku,state,len(variants) if isinstance(variants,list) else "—"))
        for item in matches[:1000]:cat_tree.insert("","end",values=item)
        cat_info.set(f"{min(1000,len(matches))} / {len(matches)} résultats filtrés" if report else "Rapport catalogue indisponible")
    search.trace_add("write",render_catalog)
    def render_snapshot(reports,c):
        nonlocal current
        current=reports
        s=summary(current)
        for key,var in values.items():var.set(s[key])
        status.set(s["freshness"]+" · Dernier inventaire : "+s["updated"]+" · "+str(data))
        cycle=mapping(current.get("integrated-cycle"))
        requested="PAUSE DEMANDÉE" if c["paused"] else "PRODUCTION AUTORISÉE"
        applied=cycle.get("control_updated_at")==c["updated_at"]
        command_state.set(requested+" · "+("Réglage lu par le moteur" if applied else "En attente de lecture par le moteur")+" · "+str(cycle.get("phase","état inconnu")))
        commercial=commerce_summary(current)
        commerce_info.set("STOCK : "+commercial["local_skus"]+" références locales · "+commercial["staged"]+" ZIP privés vérifiés · "+commercial["staging_queue"]+" en attente · "+commercial["commercial"]+" qualifiés commercialement"
            +"\nChiffrement, dernier lot : "+commercial["cipher_new"]+" nouveaux · "+commercial["cipher_verified"]+" existants vérifiés · "+commercial["cipher_queue"]+" en attente · "+commercial["cipher_errors"]+" différés"
            +"\nPréparation : "+commercial["sales_state"]+" / "+commercial["cipher_state"]+" · Transfert : "+commercial["transfer_state"]+" · Releases : "+commercial["release_state"]
            +"\nRapport vente : "+commercial["sales_time"]+(" (récent)" if commercial["sales_fresh"] else " (ancien ou indisponible)")+" · "+commercial["payment"])
        commerce_site.set("SITE : "+commercial["publication_state"]+" · Commande publication "+("autorisée" if c["modules"]["publication"] else "suspendue")+" · "+commercial["public_count"]+" métadonnées distantes rapportées · "+commercial["public_added"]+" ajoutées au dernier cycle · "+commercial["local_metadata"]+" exportables"
            +"\nDernier rapport : "+commercial["publication_time"]+(" (récent)" if commercial["publication_fresh"] else " (ancien ou indisponible)")+" · Une synchronisation du catalogue ne confirme pas le téléchargement.")
        render_stock()
        detail.set("Objectif : "+commercial["made"]+" / "+commercial["target"]+" systèmes distincts · Restants : "+commercial["remaining"]+" · Dernier rythme : "+commercial["rate"]+" · Cycles sans hausse : "+commercial["cycles_without_growth"]+"\nDernier état moteur : "+str(cycle.get("phase","—"))+" / "+str(cycle.get("current_stage") or "—")+" · "+s["cycle_updated"]+
                   "\nÉtat rapporté, pas une preuve de présence du processus. Paiements non pilotés.")
        stage_tree.delete(*stage_tree.get_children())
        health, explanation = runner_health(current.get("runner-status"))
        stage_tree.insert("", "end", values=("Superviseur FLUX", health, explanation))

        plan=mapping(current.get("titan-plan"))
        for key,value in mapping(plan.get("tasks")).items():
            stage_tree.insert("","end",values=("File : "+key,count(value),"Tâches persistantes"))
        for key,value in mapping(mapping(current.get("integrated-cycle")).get("stages")).items():
            v=mapping(value)
            stage_tree.insert("","end",values=(key,v.get("status","—"),v.get("error",str(v.get("seconds","—"))+" s")))
        local=mapping(plan.get("local_design"))
        if local:stage_tree.insert("","end",values=("Ollama",local.get("status","rapport")," / ".join(str(local.get(k,"—")) for k in ("accepted","rejected","duplicate"))+" (acceptés/rejetés/doublons)"))
        gaps=mapping(local.get("capability_gap_backlog"))
        if gaps.get("advisory_only") is True:
            stage_tree.insert("","end",values=("Conception : capacités manquantes",count(gaps.get("unresolved")),"Avis de conception, pas des produits ni une preuve de marché"))
        stage_tree.insert("","end",values=("Applications indépendantes",s["manufactured_standalone_apps"],"Fonctions autonomes distinctes ; déclinaisons non comptées"))
        stage_tree.insert("","end",values=("Sites indépendants",s["manufactured_standalone_sites"],"Fonctions web distinctes ; déclinaisons non comptées"))
        design=mapping(current.get("design-status"))
        if design:stage_tree.insert("","end",values=("TITAN : "+str(design.get("step","—")),design.get("status","—"),stamp(design.get("updated_at"))))
        family=mapping(current.get("family-status"))
        for key,value in mapping(family.get("families")).items():
            v=mapping(value)
            stage_tree.insert("","end",values=("Générateur : "+key,v.get("status","—"),str(v.get("error") or ("Ajouts : "+str(v.get("added","—"))))))
        for key,label in (("publication-status","Publication"),("sales-status","Préparation commerciale")):
            v=mapping(current.get(key))
            stage_tree.insert("","end",values=(label,v.get("status","Non confirmé"),str(v.get("error") or stamp(v.get("updated_at")))))
        sales=mapping(current.get("sales-status"))
        staged=mapping(sales.get("local_staging_counts"))
        if sales.get("local_staging_status"):
            stage_tree.insert("","end",values=("ZIP privés locaux",sales["local_staging_status"],f"Vérifiés : {staged.get('staged_exact_zip',0)} · En attente : {staged.get('queued',0)} · Anomalies : {sum(v for k,v in staged.items() if k not in ('staged_exact_zip','queued') and type(v) is int)}"))
        resource=mapping(current.get("resource-status"))
        if resource:
            configured=mapping(resource.get("configured_limits"));effective=mapping(resource.get("limits"))
            stage_tree.insert("","end",values=("Ressources / "+str(resource.get("stage","—")),"Capacité ajustée",
                " · ".join(f"{key} : {count(effective.get(key))}/{count(configured.get(key))}" for key in ("batch","workers","proposals"))))
            reasons=resource.get("reasons",[])
            if isinstance(reasons,list) and reasons:stage_tree.insert("","end",values=("Limitations de ressources","Rapportées",", ".join(str(x) for x in reasons)))
        handover=mapping(current.get("handover-status"))
        if handover:
            stage_tree.insert("","end",values=("Recette globale","À terminer" if handover.get("handover_ready") is not True else "Rapport validé",
                count(handover.get("passed"))+" / "+count(handover.get("required"))+" contrôles rapportés"))
        render_qualification()
        render_catalog()
    # Report I/O may be slow on a busy disk. Read off the Tk thread;
    # all widget updates remain on the main thread.
    import queue, threading
    completion=queue.Queue(maxsize=1)
    reading=False
    revision=0
    refreshed=tk.StringVar(value="En attente de la première lecture")
    tk.Label(root,textvariable=refreshed,bg=bg,fg=muted,anchor="w").pack(fill="x",padx=24,pady=(0,4))
    def refresh():
        nonlocal reading
        if reading:return
        reading=True
        refreshed.set("Actualisation en cours…")
        refresh_button.configure(state="disabled",text="Lecture…")
        def read_worker():
            try:completion.put((snapshot(data),control_api.load(data)))
            except Exception:completion.put(None)
        start_worker(read_worker,"FLUX-reports")
        post(50,finish_refresh)
    def finish_refresh():
        nonlocal reading,revision
        try:result=completion.get_nowait()
        except queue.Empty:
            post(50,finish_refresh)
            return
        try:
            if result is None:raise ValueError("report unavailable")
            render_snapshot(*result)
            revision+=1
            readable=sum(v is not None for v in result[0].values())
            refreshed.set(f"Rapports actualisés à {datetime.now():%H:%M:%S} · Lecture n° {revision} · {readable}/{len(REPORTS)} lisibles")
        except Exception:
            # pythonw has no console; show the failure and retry on the next tick.
            refreshed.set("Actualisation incomplète. Les dernières données lisibles restent affichées ; nouvelle tentative dans 10 s.")
        finally:
            reading=False
            refresh_button.configure(state="normal",text="Actualiser")
    refresh_button=ttk.Button(tools,text="Actualiser",command=refresh)
    refresh_button.pack(side="right")
    tk.Label(root,text="Actualise les rapports toutes les 10 s. Pour une nouvelle version, fermer puis rouvrir le tableau (sans arrêter l’usine).",bg=bg,fg=muted,wraplength=950).pack(pady=(0,10))
    def tick():
        try:refresh()
        finally:post(10000,tick)
    tick()
    try:
        root.mainloop()
    finally:
        # A window can be closed while a local read is in flight. Its widget
        # frame stays alive on the GUI thread until bounded workers have exited.
        for worker in workers:
            worker.join(timeout=30)

def main():
    parser=argparse.ArgumentParser(description=NAME)
    parser.add_argument("--data",type=Path,default=default_data())
    parser.add_argument("--install-shortcut",action="store_true")
    args=parser.parse_args()
    if args.install_shortcut:
        print(install_shortcut(args.data))
    else:
        launch(args.data)

if __name__=="__main__":
    main()


