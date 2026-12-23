"""Bounded encrypted health reports. Never transmit transcripts, paths or credentials."""
import base64
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
import urllib.request
import zlib

import factory_control

BRANCH = "flux-titan-diagnostics"
URL = "https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/contents/heartbeat.json"
INTERVAL = 900
RETRY = 300
MODULUS = "sHUtr/fAnCzIlOcU9sCYvyOAyij6HrrkDz1yI3iEVvNOGsRH1TQjOmVfk21YB8Fh6jgucSO/MGcnaGTOxRFy1Ep06UiiR5BuoYwlvF0rzLOntsDFuLy6n3IyPHXLwBg4B1YKXAwrxBNgLJ3DMBetF87f4+WCmZobKU0Jrva9vzZEU5bDQaFMrm+9o7+83bhAZJR16DrG/LRBuamJBvDI8b3YY7KKJHH8xAoohalKdPthtf0UVzXamEPcmnH7qAMgG7lYZdCDBJxFuflMgnergv1rRBpImxoZ7pBqQpDHNqTqFX4ToZO9MMFBA7JkWcGLWIcdGZCbY4V73JGARFWIflkrzVQJZ9cRDdAfmcdioYG2tsiLAeP/fUwc0G9Qd8cs5FYLaz/OjA0cI54SKPMxQCfK8n35017wvthpm4UMFcNMiS9RvVgdiFTYzLFdzyK8aYvLEg9de0wxJOxrmMfZNoCkkSrZIans4dc7lEyjDmtNH8ezlq2xXWa28ZhjgHfzDiWR9KBUWoLxOufVpDh7n1tu8yOLK00xigm9z9WTf0GIWlOdA2aVKNunYmmzJkGMGM5v9FhFSkNf26E37s8c2qhCQh8775FIMilZhncjBCXXxuZ2qnpHMYf3ulU+D9aFuO1Uvxw9/K6fNMAkByBW2ky7Jk5hwTcoWVuDkWVIGCE="
EXPONENT = "AQAB"
STAGES = ("design_and_build", "production", "inventory_and_publication", "storage", "commerce_tests", "sales_preparation", "capacity")
STATUS = frozenset(("running", "returned", "paused", "failed", "cycle_finished", "paused_low_disk", "between_stages",
    "service_deferred", "disabled_or_source_missing", "resource_deferred", "deferred", "completed",
    "ready", "task_missing", "task_not_ready", "task_identity_mismatch", "start_requested", "port_open_unverified",
    "cooldown", "recovery_deferred", "awaiting_catalog_token", "version_conflicts", "synchronized",
    "awaiting_private_commerce_storage", "awaiting_transfer_approvals", "awaiting_node_runtime", "awaiting_runtime",
    "awaiting_master_key", "awaiting_encrypted_staging", "awaiting_release_configuration", "awaiting_release_credentials",
    "disabled", "local_preparation_complete", "local_plan_ready_remote_not_verified", "awaiting_staging",
    "verified_encrypted_assets", "no_new_candidates", "preview", "release_preflight_deferred",
    "awaiting_archive_key_runtime", "awaiting_server_private_storage", "awaiting_explicit_paths",
    "awaiting_store_credentials", "awaiting_cloud_transfer", "partial_or_deferred", "ok", "passed", "timeout", "source_changed"))
STEPS = frozenset(("intake", "discovery", "innovation_evaluation", "queue_and_build", "ollama",
    "local_proposal_evaluation", "local_proposal_build", "webapp_editions", "make_editions", "static_sites", "experimental", "cycle",
    "selftest", "selftest_gate", "selftest_suite"))
ERRORS = frozenset(("OSError","ValueError","RuntimeError","TimeoutError","TimeoutExpired","HTTPError","URLError",
    "PermissionError","FileNotFoundError","OperationalError","ImportError","family_failure",
    "CatalogCapacityError","CalledProcessError","MemoryError","JSONDecodeError","ConnectionError","KeyError","TypeError"))
COUNTERS = ("unique_skus","functional_candidates","manufactured_products","verified_experimental_archives",
    "business_review_pending","commercially_qualified","verified_new_capabilities","webapp_editions","analysis_apps","make_editions","static_sites")
REASONS = frozenset(("catalogue_discovery_complete","no_approved_build_returned","business_review_pending",
    "local_design_service_deferred","local_design_disabled_or_source_missing","local_design_resource_deferred",
    "resource_memory_measurement_unavailable","resource_critical_memory_pressure","resource_low_available_memory",
    "resource_moderate_memory_pressure","resource_cpu_load_high","resource_evaluation_backpressure",
    "resource_evaluation_disabled","resource_low_disk","resource_operator_pause","awaiting_server_private_storage",
    "cloud_awaiting_transfer_approvals","cloud_awaiting_node_runtime","cloud_awaiting_store_credentials"))
def enum(value, allowed):
    return value if isinstance(value,str) and value in allowed else None

def integer(value, maximum=10**9):
    return value if type(value) is int and 0 <= value <= maximum else None

def read(state, name):
    try:
        p = state / name
        if p.is_symlink() or p.stat().st_size > 2_000_000: return {}
        value = json.loads(p.read_text(encoding="utf-8-sig"))
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError,TypeError):
        return {}

def obj(value):
    return value if isinstance(value,dict) else {}

def age(record, field, now):
    value=record.get(field)
    return min(8640000,int(now-value)) if type(value) in (float,int) and 0 < value <= now else None

def snapshot(state, now=None):
    now = time.time() if now is None else now
    cycle = read(state,"integrated-cycle.json")
    selftest = read(state,"titan-selftest.json")
    design = read(state,"design-status.json")
    plan = read(state,"titan-plan.json")
    flow = read(state,"throughput-status.json")
    pub = read(state,"publication-status.json")
    sales = read(state,"sales-status.json")
    counters=obj(flow.get("counters"))
    delta=obj(flow.get("delta"))
    stages=obj(cycle.get("stages"))
    local=obj(plan.get("local_design"))
    recovery=obj(plan.get("ollama_recovery"))
    cloud=obj(sales.get("cloud_preflight"))
    report={"v":1,"t":int(now),"cycle_age":age(cycle,"updated_at",now),
            "phase":enum(cycle.get("phase"),STATUS),"stage":enum(cycle.get("current_stage"),STAGES),
            "step":enum(design.get("step"),STEPS),"step_age":age(design,"updated_at",now),
            "selftest":[enum(selftest.get("status"),STATUS),enum(selftest.get("active_suite"),("test_titan_queue","test_titan_intelligence","test_titan_innovation","test_titan_discovery","test_titan_objects")),integer(selftest.get("tests_run")),age(selftest,"updated_at",now)],
            "stages":[[enum(obj(stages.get(s)).get("status"),STATUS),enum(obj(stages.get(s)).get("error"),ERRORS)] for s in STAGES],
            "flow_age":age(flow,"updated_at",now),"counts":[integer(counters.get(k)) for k in COUNTERS],
            "growth":[integer(delta.get(k)) for k in ("unique_skus","manufactured_products")],
            "stalled":integer(flow.get("cycles_without_growth")), "plan_age":age(plan,"generated_at",now),
            "ollama":enum(local.get("status"),STATUS),"recovery":enum(recovery.get("status"),STATUS),
            "accepted":integer(local.get("accepted")), "review":[integer(local.get(k)) for k in ("review_requests","review_deferred","rejected","duplicate")], "publication_age":age(pub,"updated_at",now),
            "publication":enum(pub.get("status"),STATUS),"pub_error":enum(pub.get("error"),ERRORS),
            "http":integer(pub.get("http_code"),599),"added":integer(pub.get("added_metadata")),
            "sales_age":age(sales,"updated_at",now),"sales":enum(sales.get("status"),STATUS),
            "cloud":enum(cloud.get("status"),STATUS),"node":cloud.get("node_available") if type(cloud.get("node_available")) is bool else None,
            "encrypted":enum(obj(sales.get("encrypted_staging")).get("status"),STATUS),
            "release":enum(obj(sales.get("encrypted_release")).get("status"),STATUS),
            "reasons":sorted({v for v in flow.get("reasons",[]) if isinstance(v,str) and v in REASONS}) if isinstance(flow.get("reasons"),list) else []}
    return report

def encrypt(report):
    """Windows CNG standard RSA-OAEP-SHA256; no plaintext fallback."""
    report={k:v for k,v in report.items() if v is not None}
    payload=zlib.compress(json.dumps(report,separators=(",",":"),allow_nan=False).encode(),9)
    if len(payload)>446:
        # Keep the cycle facts, omit nonessential historical detail.
        report={k:v for k,v in report.items() if k not in ("reasons","stages")}
        payload=zlib.compress(json.dumps(report,separators=(",",":"),allow_nan=False).encode(),9)
    if len(payload)>446:
        report={k:v for k,v in report.items() if k in ("v","t","cycle_age","phase","stage","step","step_age","selftest","counts","growth","ollama","accepted","publication","pub_error","sales","cloud","node","encrypted","release")}
        payload=zlib.compress(json.dumps(report,separators=(",",":"),allow_nan=False).encode(),9)
    if len(payload)>446: raise ValueError("diagnostic too large")
    ps=shutil.which("powershell.exe")
    if not ps: raise OSError("Windows encryption runtime unavailable")
    command=("$ErrorActionPreference='Stop'; $p=New-Object System.Security.Cryptography.RSAParameters;"
        "$p.Modulus=[Convert]::FromBase64String('"+MODULUS+"');"
        "$p.Exponent=[Convert]::FromBase64String('"+EXPONENT+"');"
        "$r=New-Object System.Security.Cryptography.RSACng; try { $r.ImportParameters($p);"
        "$b=[Convert]::FromBase64String($env:FLUX_HEALTH_PAYLOAD);"
        "[Console]::Write([Convert]::ToBase64String($r.Encrypt($b,[System.Security.Cryptography.RSAEncryptionPadding]::OaepSHA256)))"
        "} finally {$r.Dispose()}")
    env={k:v for k,v in os.environ.items() if k.upper() in ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP","PATHEXT","COMSPEC","USERPROFILE","LOCALAPPDATA","APPDATA","HOMEDRIVE","HOMEPATH","PROGRAMDATA","ALLUSERSPROFILE")}
    env["FLUX_HEALTH_PAYLOAD"]=base64.b64encode(payload).decode("ascii")
    result=subprocess.run([ps,"-NoProfile","-NonInteractive","-Command",command],
        stdin=subprocess.DEVNULL,capture_output=True,timeout=30,check=True,env=env,
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    ciphertext=base64.b64decode(result.stdout.strip(),validate=True)
    if len(ciphertext)!=512: raise ValueError("invalid encrypted diagnostic")
    return {"schema":1,"cipher":"RSA-OAEP-SHA256+zlib","ciphertext":base64.b64encode(ciphertext).decode("ascii")}

def publish(envelope, token):
    # URL and branch are fixed; never upload to main or follow a redirected request with credentials.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(NoRedirect())
    headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","User-Agent":"LEVIF-FLUX-Diagnostics","Content-Type":"application/json"}
    def request(url, data=None):
        with opener.open(urllib.request.Request(url,data=data,headers=headers,method="PUT" if data else "GET"),timeout=10) as reply:
            return json.loads(reply.read(16384))
    current=request(URL+"?ref="+BRANCH)
    sha=current.get("sha")
    if current.get("path")!="heartbeat.json" or not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha):
        raise ValueError("diagnostic destination not initialized")
    payload={"message":"FLUX: encrypted health report","branch":BRANCH,"sha":sha,
             "content":base64.b64encode(json.dumps(envelope,separators=(",",":")).encode()).decode()}
    result=request(URL,json.dumps(payload).encode())
    if not isinstance(obj(result.get("content")).get("sha"),str): raise ValueError("unconfirmed health report")

def tick(state, token):
    now=time.time()
    previous=read(state,"remote-diagnostics-status.json")
    last=previous.get("attempt_at")
    wait=INTERVAL if previous.get("status")=="sent" else RETRY
    if type(last) in (int,float) and 0<=now-last<wait: return False
    report_path=state/"remote-diagnostics-status.json"
    factory_control.atomic_json(report_path,{"attempt_at":now,"status":"sending"})
    try:
        publish(encrypt(snapshot(state,now)),token)
        status="sent"
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        status="deferred"
    factory_control.atomic_json(report_path,{"attempt_at":now,"status":status})
    return status=="sent"

@contextlib.contextmanager
def monitor(state):
    token=os.environ.get("FLUX_CATALOG_TOKEN")
    if os.name!="nt" or not token or os.environ.get("FLUX_REMOTE_DIAGNOSTICS_DISABLED")=="1":
        yield
        return
    stop=threading.Event()
    def work():
        while not stop.is_set():
            try: tick(state,token)
            except Exception: pass  # Diagnostics must never stop production.
            stop.wait(60)
    t=threading.Thread(target=work,daemon=True,name="flux-health-report")
    t.start()
    try: yield
    finally:
        stop.set()
        t.join(timeout=1)
