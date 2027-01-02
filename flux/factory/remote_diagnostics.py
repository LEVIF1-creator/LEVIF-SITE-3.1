"""Bounded encrypted health reports. Never transmit transcripts, paths or credentials."""
import base64
import contextlib
import json
import os
from pathlib import Path
import re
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
# The API returns base64 content plus commit metadata. A complete encrypted
# report with the current proof groups already exceeds 16 KiB in its wrapper.
MAX_GITHUB_RESPONSE = 128 * 1024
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

def _commerce_file_signature(path):
    import stat
    if path.is_symlink() or path.resolve()!=path:
        raise ValueError("unsafe commerce diagnostic record")
    info=path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("invalid commerce diagnostic record")
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)

def _commerce_read(path,maximum):
    before=_commerce_file_signature(path)
    if not 0<before[2]<=maximum:
        raise ValueError("commerce diagnostic record exceeds bound")
    with path.open("rb") as stream:raw=stream.read(maximum+1)
    if len(raw)!=before[2] or len(raw)>maximum or _commerce_file_signature(path)!=before:
        raise RuntimeError("commerce diagnostic record changed")
    return raw,before

def _commerce_counts(data):
    """Return only numeric aggregate evidence; never forward report contents."""
    if not isinstance(data,dict) or any(data.get(k) is not False for k in (
            "commercial_activation","live_checkout_verified","live_delivery_verified")):return None
    boolean_keys=("offline_tests_passed","offline_python_tests_passed","offline_node_tests_passed")
    number_keys=("tests_run","node_tests_run","node_tests_passed","node_tests_skipped","node_database_tests_not_run")
    if any(type(data.get(k)) is not bool for k in boolean_keys) or any(integer(data.get(k),1_000_000) is None for k in number_keys):return None
    lists=("failures","errors","skipped","node_external_suites_not_run")
    if any(not isinstance(data.get(k),list) or len(data[k])>10_000 for k in lists):return None
    node_state=enum(data.get("node_status"),("passed","failed","unavailable","suite_incomplete","invalid_result","deferred"))
    if node_state is None:return None
    py=bool(data["tests_run"]>0 and all(not data[k] for k in ("failures","errors","skipped")))
    count_ok=data["node_tests_passed"]+data["node_tests_skipped"]<=data["node_tests_run"]
    node=(node_state=="passed" and data["node_tests_passed"]>0
        and data["node_tests_run"]==data["node_tests_passed"]+data["node_tests_skipped"]
        and data["node_tests_skipped"]==data["node_database_tests_not_run"])
    if (not count_ok or data["offline_python_tests_passed"] is not py or data["offline_node_tests_passed"] is not node
        or (node_state=="passed")!=node or data["offline_tests_passed"]!=(py and node)):return None
    return {"offline_passed":py and node,"python_passed":py,"node_passed":node,
        "python_tests":data["tests_run"],"python_failures":len(data["failures"]),
        "python_errors":len(data["errors"]),"python_skipped":len(data["skipped"]),
        "node_status":node_state,"node_tests":data["node_tests_run"],"node_passed_tests":data["node_tests_passed"],
        "node_skipped_tests":data["node_tests_skipped"],"database_tests_not_run":data["node_database_tests_not_run"],
        "external_suites_not_run":len(data["node_external_suites_not_run"])}

def commerce_audit_snapshot(state,now=None):
    """Check the actual current local audit source/runtime stamp, without running tests."""
    now=int(time.time() if now is None else now)
    base={"v":1,"kind":"commerce_audit","t":now,"commercial_activation":False,
          "live_checkout_verified":False,"live_delivery_verified":False}
    result=dict(base,status="missing")
    try:
        state=Path(state).resolve()
        report=state/"commerce-audit.json";stamp=state/"commerce-audit.sha256"
        try:
            raw,sig=_commerce_read(report,1_000_000)
        except FileNotFoundError:return result
        except ValueError:return dict(base,status="invalid_report")
        def unique_pairs(pairs):
            obj={}
            for key,value in pairs:
                if key in obj:raise ValueError("duplicate audit field")
                obj[key]=value
            return obj
        try:data=json.loads(raw.decode("utf8"),object_pairs_hook=unique_pairs)
        except (UnicodeError,ValueError,TypeError):return dict(base,status="invalid_report")
        if not isinstance(data,dict):return dict(base,status="invalid_report")
        claimed=data.get("source_fingerprint")
        if claimed is None:return dict(base,status="stale")
        if not isinstance(claimed,str) or not re.fullmatch(r"[a-f0-9]{64}",claimed):return dict(base,status="invalid_report")
        # Use the same function and actual Python/Node runtime as the audited
        # factory, not a second hand-maintained source list or a cached digest.
        import factory
        current=factory.commerce_audit_fingerprint(factory.ROOT/"flux"/"marketplace")
        if claimed!=current:return dict(base,status="stale")
        counts=_commerce_counts(data)
        if counts is None:return dict(base,status="invalid_report")
        if _commerce_file_signature(report)!=sig:return dict(base,status="deferred")
        result=dict(base,**counts,status="failed")
        seconds=now-sig[3]/1_000_000_000
        if 0<=seconds<8640000:result["report_age"]=int(seconds)
        if not counts["offline_passed"]:return result
        # Successful audit writes the report first, then its matching stamp.
        # A current report alone is therefore pending, not verified success.
        try:
            stamp_raw,stamp_sig=_commerce_read(stamp,128)
            text=stamp_raw.decode("ascii")
        except FileNotFoundError:return dict(result,status="pending_stamp")
        except (ValueError,UnicodeError):return dict(base,status="invalid_stamp")
        if not re.fullmatch(r"[a-f0-9]{64}",text):return dict(base,status="invalid_stamp")
        if text!=current:return dict(result,status="pending_stamp")
        if _commerce_file_signature(report)!=sig or _commerce_file_signature(stamp)!=stamp_sig:
            return dict(base,status="deferred")
        return dict(result,status="passed")
    except (OSError,ValueError,TypeError,RuntimeError,ImportError,AttributeError,OverflowError):
        return dict(base,status="deferred")

def commerce_audit_ready_for_state(state):
    # Actual Windows factory state, including the first cycle where the
    # audit report does not yet exist. Avoid adding unrelated test heartbeats.
    return os.name=="nt" and (state/"titan-queue.db").is_file()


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
    runtime=read(state,"node-runtime-status.json")
    py_runtime=read(state,"python-runtime-status.json")
    cutover=read(state,"python-cadence-cutover.json") or read(state,"python-launcher-cutover.json")
    counters=obj(flow.get("counters"))
    delta=obj(flow.get("delta"))
    stages=obj(cycle.get("stages"))
    local=obj(plan.get("local_design"))
    recovery=obj(plan.get("ollama_recovery"))
    cloud=obj(sales.get("cloud_preflight"))
    report={"v":1,"t":int(now),"cycle_age":age(cycle,"updated_at",now),
            "phase":enum(cycle.get("phase"),STATUS),"stage":enum(cycle.get("current_stage"),STAGES),
            "step":enum(design.get("step"),STEPS),"step_age":age(design,"updated_at",now),
            "selftest":[enum(selftest.get("status"),STATUS),enum(selftest.get("active_suite"),("test_titan_queue","test_titan_intelligence","test_titan_innovation","test_titan_innovation_curated","test_titan_innovation_a","test_titan_innovation_b","test_titan_discovery","test_titan_objects","test_titan_exact_review","test_titan_literal_compare","test_titan_profession_evidence","test_titan_dataflow","test_titan_storage","test_quality_budget")),integer(selftest.get("tests_run")),age(selftest,"updated_at",now)],
            "stages":[[enum(obj(stages.get(s)).get("status"),STATUS),enum(obj(stages.get(s)).get("error"),ERRORS)] for s in STAGES],
            "flow_age":age(flow,"updated_at",now),"counts":[integer(counters.get(k)) for k in COUNTERS],
            "growth":[integer(delta.get(k)) for k in ("unique_skus","manufactured_products")],
            "stalled":integer(flow.get("cycles_without_growth")), "plan_age":age(plan,"generated_at",now),
            "occupation_coverage":[integer(obj(obj(plan.get("innovation")).get("manufactured_occupation_coverage")).get(k)) for k in ("occupations","occupations_with_multiple_distinct","max_distinct_for_one_occupation")],
            "ollama":enum(local.get("status"),STATUS),"recovery":enum(recovery.get("status"),STATUS),
            "accepted":integer(local.get("accepted")), "review":[integer(local.get(k)) for k in ("review_requests","review_deferred","rejected","duplicate")],
            "review_reason_counts":[integer(obj(local.get("review_reasons")).get(k)) for k in ("fit","need_mismatch","missing_inputs","unnecessary_complexity","unsupported_assumptions","invalid_review","invalid_snapshot","not_auto_manufacturable","service_deferred")], "publication_age":age(pub,"updated_at",now),
            "publication":enum(pub.get("status"),STATUS),"pub_error":enum(pub.get("error"),ERRORS),
            "http":integer(pub.get("http_code"),599),"added":integer(pub.get("added_metadata")),
            "sales_age":age(sales,"updated_at",now),"sales":enum(sales.get("status"),STATUS),
            "cloud":enum(cloud.get("status"),STATUS),"node":cloud.get("node_available") if type(cloud.get("node_available")) is bool else None,
            "node_runtime":enum(runtime.get("status"),("runtime_path_available","runtime_private_active","runtime_standard_active","runtime_disabled","runtime_downloading","runtime_verified","runtime_deferred","runtime_low_disk","runtime_unsupported_arch","runtime_activation_deferred","runtime_existing_conflict")),
            "python_runner_updated":integer(py_runtime.get("updated")),
            "python_launcher_cutover":enum(cutover.get("status"),("checking","armed","restart_requested","restart_complete","cadence_current","not_independent_scheduled_parent","deferred_cadence_hash","not_shared_scheduled_parent","deferred_task_identity","deferred_task_lookup","deferred_task_state","deferred_task_owner","deferred_task_action","deferred_task_script","deferred_watchdog_lookup","deferred_watchdog_action","deferred_watchdog_multiple","deferred_watchdog_owner","deferred_watchdog_exec","deferred_watchdog_command","deferred_watchdog_flags","deferred_watchdog_repair","deferred_watchdog_helper","deferred_watchdog_readback","deferred_watchdog_trigger","deferred_watchdog_disabled","deferred_watchdog_schedule","deferred_active_worker","deferred_unverified_idle","deferred_stop_refused","deferred")),
            "proposal":[integer(local.get(k)) for k in ("review_candidates","proposal_candidates","proposal_requests","proposal_rejected","review_pending","proposal_no_fit","proposal_invalid","proposal_seen")],
            "python_runtime":enum(py_runtime.get("status"),("runtime_verified","runtime_private_active","runtime_downloading","runtime_deferred","runtime_existing_conflict","runtime_probe_failed","runtime_low_disk","unsupported_architecture")),
            "encrypted":enum(obj(sales.get("encrypted_staging")).get("status"),STATUS),
            "archive_key_enrollment":enum(sales.get("archive_key_enrollment"),("not_windows","no_pending_enrollment","awaiting_staging","archive_key_conflict","archive_key_enrolled","archive_key_enrollment_deferred")),
            "release":enum(obj(sales.get("encrypted_release")).get("status"),STATUS),
            "reasons":sorted({v for v in flow.get("reasons",[]) if isinstance(v,str) and v in REASONS}) if isinstance(flow.get("reasons"),list) else []}
    return report

# The 15-minute health report can miss an alternating proposal/review cycle.
# Publish cumulative persisted counters, never a need, prompt or raw contract.
REVIEW_STATUSES=("pending","accept","reject","rejected")
REVIEW_HISTORY_REASONS=("fit","need_mismatch","missing_inputs","unnecessary_complexity","unsupported_assumptions","invalid_review","invalid_snapshot","not_auto_manufacturable")
# Fixed private counts of unmet capability categories, never need IDs or model text.
GAP_ORDER=("missing_data_contract","numeric_operation","temporal_logic","optimization","text_processing","file_processing","state_transition","interactive_application","public_website","external_service","other","unspecified")
# Only fixed reason codes, never raw hardware details or operator settings.
POWER_REASONS=("memory_measurement_unavailable","critical_memory_pressure","low_available_memory",
    "moderate_memory_pressure","cpu_load_high","windows_resource_measurement_unavailable",
    "windows_memory_reserve","windows_cpu_saturated","windows_cpu_high","windows_ollama_memory_reserve",
    "evaluation_backpressure","evaluation_disabled","low_disk","operator_pause")

def design_review_snapshot(state,now):
    report=read(state,"titan-plan.json")
    local=obj(report.get("local_design"))
    totals=local.get("review_history")
    cycle=read(state,"integrated-cycle.json")
    design=obj(obj(cycle.get("stages")).get("design_and_build"))
    failed=design.get("status")=="failed"
    decision=obj(obj(report.get("resource_decisions")).get("ollama"))
    sample_age=age(report,"generated_at",now)
    # When the whole design stage is deferred there may be no new plan.
    # Report the last actual guard sample only when it is fresher.
    guard=read(state,"resource-status.json")
    guard_age=age(guard,"updated_at",now)
    if guard.get("stage")=="resource_guard" and guard_age is not None and (sample_age is None or guard_age<sample_age):
        decision=guard;sample_age=guard_age
    if not isinstance(totals,dict) and not failed and not decision:return None
    proof={"v":1,"kind":"design_review_history","t":int(now),"plan_age":age(report,"generated_at",now),
           "design_stage":[enum(design.get("status"),STATUS),enum(design.get("error"),ERRORS)],
           "cycle_age":age(cycle,"updated_at",now),
           "design_step":enum(read(state,"design-status.json").get("step"),STEPS)}
    if decision:
        fields=("batch","workers","prototypes","proposals")
        configured=obj(decision.get("configured_limits"));effective=obj(decision.get("limits"))
        ram=obj(decision.get("resources")).get("available_memory_bytes")
        band=(0 if ram<1024**3 else 1 if ram<3*1024**3 else 2 if ram<6*1024**3 else 3) if type(ram) is int and ram>=0 else None
        proof.update(power=[integer(configured.get(k),50) for k in fields]+[integer(effective.get(k),50) for k in fields]+[band],
                     power_requests=[integer(local.get(k),10) for k in ("proposal_requests","review_requests")])
        reasons=decision.get("reasons")
        if isinstance(reasons,list):
            proof["power_reason_mask"]=sum(1<<i for i,k in enumerate(POWER_REASONS) if k in reasons)
        proof["power_age"]=sample_age
        # Coarse private quarter-GiB buckets only, capped at six GiB. Never
        # expose model metadata, process lists or exact machine memory.
        reserve=decision.get("ollama_reserve_bytes")
        quarter=1024**3//4
        if type(reserve) is int and 18*quarter<=reserve<=24*quarter and reserve%quarter==0 and type(ram) is int and ram>=0:
            proof["ram_q"]=[min(24,ram//quarter),reserve//quarter]
    recycle=read(state,"python-memory-recycle.json")
    if recycle:
        status=enum(recycle.get("status"),("checking","armed","restart_requested","restart_complete",
            "memory_runner_recent","memory_measurement_unavailable","memory_already_recovered",
            "not_independent_scheduled_parent","deferred_task_identity","deferred_task_lookup",
            "deferred_task_state","deferred_task_owner","deferred_task_action","deferred_task_script",
            "deferred_cadence_hash","deferred_watchdog_lookup","deferred_watchdog_multiple",
            "deferred_watchdog_owner","deferred_watchdog_exec","deferred_watchdog_command",
            "deferred_watchdog_helper","deferred_watchdog_readback","deferred_watchdog_trigger",
            "deferred_watchdog_disabled","deferred_watchdog_schedule","deferred_active_worker",
            "deferred_unverified_idle","deferred_stop_refused","deferred"))
        if status is not None:proof["memory_recycle"]=[status,age(recycle,"updated_at",now)]
    relief=read(state,"console-scrollback-status.json")
    status=enum(relief.get("status"),("attempting","unsupported","gain","no_gain"))
    if status is not None:
        quarter=1024**3//4
        def coarse(value):
            return min(24,value//quarter) if type(value) is int and value>=0 else None
        console_relief=[status,coarse(relief.get("before")),coarse(relief.get("after")),age(relief,"updated_at",now)]
    if isinstance(totals,dict):
        statuses=obj(totals.get("statuses"));reasons=obj(totals.get("reasons"))
        proof.update(statuses=[integer(statuses.get(k,0)) for k in REVIEW_STATUSES],
                     reasons=[integer(reasons.get(k,0)) for k in REVIEW_HISTORY_REASONS],
                     pending_due=integer(totals.get("pending_due")))
    matrix=local.get("review_kind_recent")
    if (isinstance(matrix,list) and len(matrix)==6 and all(isinstance(row,list) and len(row)==4
        and all(type(v) is int and 0<=v<=32 for v in row) for row in matrix)
        and sum(map(sum,matrix))<=32):
        proof["recent_kind_matrix"]=matrix
    backlog=local.get("capability_gap_backlog")
    if isinstance(backlog,dict) and backlog.get("advisory_only") is True:
        gaps=backlog.get("gaps")
        total=integer(backlog.get("unresolved"))
        if (isinstance(gaps,dict) and set(gaps)<=set(GAP_ORDER) and total is not None
            and all(integer(v) is not None for v in gaps.values()) and sum(gaps.values())==total):
            counts=[gaps.get(k,0) for k in GAP_ORDER]
            # Never endanger the essential health receipt by adding optional metrics.
            trial=dict(proof,gap_counts=counts)
            if len(zlib.compress(json.dumps(trial,separators=(",",":"),allow_nan=False).encode(),9))<=446:
                proof=trial
    if status is not None:
        trial=dict(proof,console_relief=console_relief)
        if len(zlib.compress(json.dumps(trial,separators=(",",":"),allow_nan=False).encode(),9))<=446:
            proof=trial
    return proof

def production_resource_snapshot(state,now):
    """Independent encrypted envelope; no IDs, paths, prompts, process lists."""
    plan=read(state,"titan-plan.json")
    q=obj(plan.get("approved_queue_diagnostic"))
    memory=read(state,"ollama-memory-observation.json")
    proof={"v":1,"kind":"production_resource","t":int(now)}
    if q:
        decision=obj(obj(plan.get("resource_decisions")).get("queue_and_build"))
        reasons=decision.get("reasons")
        mask=sum(1<<i for i,k in enumerate(POWER_REASONS) if k in reasons) if isinstance(reasons,list) else None
        proof["queue"]=[enum(q.get("stop"),("disabled","budget_zero","budget","gate","disk","no_claim")),
            *[integer(q.get(k),1000) for k in ("batch","workers","due","claimable","retry_wait","review","running","attempted","built")],
            mask,age(plan,"generated_at",now),q.get("sampled") if type(q.get("sampled")) is bool else None]
    if memory and enum(memory.get("status"),("returned","interrupted")) is not None:
        def coarse(value):
            return min(64,value//(1024**3//4)) if type(value) is int and value>=0 else None
        proof["memory"]=[memory["status"],*[coarse(memory.get(k)) for k in ("before","minimum","after")],
            integer(memory.get("samples"),10000),integer(memory.get("elapsed_seconds"),3600),age(memory,"updated_at",now)]
    outcome=read(state,"ollama-last-outcome.json")
    status=enum(outcome.get("status"),("completed","resource_deferred","service_deferred","paused","deferred"))
    if status is not None and integer(outcome.get("admitted"),10) not in (None,0):
        counts=obj(outcome.get("counts"))
        proof["outcome"]=[status,outcome["admitted"],*[integer(counts.get(k),1000) for k in
            ("review_requests","proposal_requests","accepted","duplicate","rejected","review_deferred",
             "proposal_no_fit","proposal_invalid","proposal_rejected","proposal_seen","review_pending")],age(outcome,"updated_at",now)]
    recovery=read(state,"ollama-post-request.json")
    mark=recovery.get("request_at")
    if type(mark) in (int,float) and mark==memory.get("updated_at") and "memory" in proof:
        def sample(key):
            value=obj(recovery.get(key))
            t=value.get("t")
            if type(t) not in (int,float) or not mark<=t<=now or type(value.get("empty")) is not bool:return None
            return [value["empty"],coarse(value.get("available")),min(8640000,int(t-mark))]
        first=sample("first");empty=sample("empty")
        if first is not None:
            proof["recovery"]=[first,empty if empty is not None and empty[0] else None]
    if not q and "memory" not in proof and "outcome" not in proof:return None
    return proof

def catalogue_gap_snapshots(state,now,root=None):
    """Private, bounded public-catalogue index references only; no need text or IDs.

    Compare the exact source revision and reconstruct the original catalogue
    identity so unrelated local records never enter telemetry. The cursor
    rotates every existing heartbeat, without modifying production state.
    """
    import hashlib,sqlite3
    root=Path(root) if root is not None else Path(__file__).resolve().parents[2]
    path=state/"titan-queue.db"
    if not path.is_file() or path.is_symlink():return {}
    sources={}
    for source,name in enumerate(("systems.json","lots.json")):
        f=root/"flux"/"metiers"/name
        try:
            if not f.is_file() or f.is_symlink() or f.stat().st_size>8*1024*1024:continue
            raw=f.read_bytes();data=json.loads(raw);revision=hashlib.sha256(raw).hexdigest()
            if source==0:
                entries=[(job,item.get("title",""),item.get("benefit","")) for job,items in sorted(data.items()) for item in items]
            else:
                entries=[(code,"Activités métier — "+name.strip(),summary) for group in data for code,name,summary in group]
            if len(entries)>100000:continue
            indices={}
            for i,(job,title,benefit) in enumerate(entries):
                if not all(isinstance(v,str) for v in (job,title,benefit)):continue
                if source==1:job=job.strip()
                title=title.strip();benefit=benefit.strip()
                if not title or not benefit:continue
                key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
                indices.setdefault(key,i)
            sources[revision]=(source,len(entries),indices)
        except (OSError,ValueError,TypeError,AttributeError,KeyError):continue
    if not sources:return {}
    groups={"numeric_operation":{},"unspecified":{},"missing_data_contract":{}}
    revisions=tuple(sources)
    try:
        with contextlib.closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=0.5)) as db:
            db.execute("PRAGMA query_only=ON")
            rows=db.execute("""SELECT n.id,n.source_revision,COALESCE(g.gap,'unspecified')
                FROM local_design_attempts a JOIN discovery_needs n ON n.id=a.need_id
                LEFT JOIN local_design_gaps g ON g.need_id=a.need_id AND g.design_revision=a.design_revision
                WHERE a.status='no_fit' AND n.source_revision IN ("""+",".join("?" for _ in revisions)+""" )
                AND NOT EXISTS (SELECT 1 FROM discovery_contract_links l JOIN innovation_needs i ON i.id=l.contract_id
                    WHERE l.need_id=a.need_id AND i.status IN ('design_approved','review_required','fixture_passed'))""",revisions)
            for key,revision,gap in rows:
                if gap not in GAP_ORDER:gap="unspecified"
                if gap not in groups:continue
                source,size,indices=sources[revision]
                index=indices.get(key)
                if index is not None:groups[gap].setdefault(revision,set()).add(index)
    except (OSError,sqlite3.Error,ValueError,TypeError):return {}
    result={}
    for gap,by_revision in groups.items():
        chunks=[];matched=sum(map(len,by_revision.values()))
        for revision,found in sorted(by_revision.items(),key=lambda x:sources[x[0]][0]):
            source,size,_=sources[revision];values=sorted(found)
            for offset in range(0,len(values),48):
                chunks.append({"v":1,"kind":"catalogue_gap_indices","t":int(now),"gap":gap,
                    "source":source,"source_revision":revision,"source_count":size,"matched":matched,
                    "source_total":len(values),"offset":offset,"indices":values[offset:offset+48]})
        if chunks:
            proof=chunks[(int(now)//INTERVAL)%len(chunks)]
            if len(zlib.compress(json.dumps(proof,separators=(",",":"),allow_nan=False).encode(),9))<=446:
                result[gap]=proof
    return result


def encrypt(report):
    """Windows CNG standard RSA-OAEP-SHA256; no plaintext fallback."""
    report={k:v for k,v in report.items() if v is not None}
    payload=zlib.compress(json.dumps(report,separators=(",",":"),allow_nan=False).encode(),9)
    if len(payload)>446:
        # Keep the cycle facts, omit nonessential historical detail.
        report={k:v for k,v in report.items() if k not in ("reasons","stages")}
        payload=zlib.compress(json.dumps(report,separators=(",",":"),allow_nan=False).encode(),9)
    if len(payload)>446:
        report={k:v for k,v in report.items() if k in ("v","t","cycle_age","phase","stage","step","step_age","selftest","counts","growth","ollama","accepted","proposal","publication","pub_error","sales","cloud","node","python_runtime","python_runner_updated","python_launcher_cutover","encrypted","archive_key_enrollment","release","occupation_coverage")}
        payload=zlib.compress(json.dumps(report,separators=(",",":"),allow_nan=False).encode(),9)
    if len(payload)>446: raise ValueError("diagnostic too large")
    # Native Windows CNG, no PowerShell subprocess, no dependency installation.
    # BCRYPT_RSAPUBLIC_BLOB and BCryptEncrypt with OAEP SHA-256:
    # https://learn.microsoft.com/windows/win32/api/bcrypt/ns-bcrypt-bcrypt_rsakey_blob
    # https://learn.microsoft.com/windows/win32/api/bcrypt/nf-bcrypt-bcryptencrypt
    if os.name!="nt": raise OSError("Windows encryption runtime required")
    import ctypes as c
    import struct
    H=c.c_void_p
    U=c.c_ulong
    P=c.c_void_p
    W=c.c_wchar_p
    class OAEP(c.Structure):
        _fields_=[("pszAlgId",W),("pbLabel",P),("cbLabel",U)]
    lib=c.WinDLL("bcrypt.dll")
    lib.BCryptOpenAlgorithmProvider.argtypes=[c.POINTER(H),W,W,U]
    lib.BCryptImportKeyPair.argtypes=[H,H,W,c.POINTER(H),P,U,U]
    lib.BCryptEncrypt.argtypes=[H,P,U,P,P,U,P,U,c.POINTER(U),U]
    lib.BCryptDestroyKey.argtypes=[H]
    lib.BCryptCloseAlgorithmProvider.argtypes=[H,U]
    for name in ("BCryptOpenAlgorithmProvider","BCryptImportKeyPair","BCryptEncrypt","BCryptDestroyKey","BCryptCloseAlgorithmProvider"):
        getattr(lib,name).restype=c.c_long
    def check(code):
        if code!=0: raise OSError("CNG encryption operation failed")
    exponent=base64.b64decode(EXPONENT,validate=True)
    modulus=base64.b64decode(MODULUS,validate=True)
    if len(modulus)!=512 or not 1<=len(exponent)<=8:raise ValueError("invalid public key")
    blob=struct.pack("<6I",0x31415352,4096,len(exponent),len(modulus),0,0)+exponent+modulus
    key_data=c.create_string_buffer(blob)
    plain=c.create_string_buffer(payload)
    output=c.create_string_buffer(512)
    alg,key=H(),H()
    info=OAEP("SHA256",None,0)
    size=U()
    try:
        check(lib.BCryptOpenAlgorithmProvider(c.byref(alg),"RSA","Microsoft Primitive Provider",0))
        check(lib.BCryptImportKeyPair(alg,None,"RSAPUBLICBLOB",c.byref(key),key_data,len(blob),0))
        check(lib.BCryptEncrypt(key,plain,len(payload),c.byref(info),None,0,output,512,c.byref(size),4))
        ciphertext=output.raw[:size.value]
    finally:
        c.memset(plain,0,len(plain))
        if key.value: lib.BCryptDestroyKey(key)
        if alg.value: lib.BCryptCloseAlgorithmProvider(alg,0)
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
            data = reply.read(MAX_GITHUB_RESPONSE + 1)
            if len(data) > MAX_GITHUB_RESPONSE:
                raise ValueError("health response limit")
            result = json.loads(data)
            if not isinstance(result, dict):
                raise ValueError("invalid health response")
            return result
    current=request(URL+"?ref="+BRANCH)
    sha=current.get("sha")
    if current.get("path")!="heartbeat.json" or not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha):
        raise ValueError("diagnostic destination not initialized")
    payload={"message":"FLUX: encrypted health report","branch":BRANCH,"sha":sha,
             "content":base64.b64encode(json.dumps(envelope,separators=(",",":")).encode()).decode()}
    result=request(URL,json.dumps(payload).encode())
    if not isinstance(obj(result.get("content")).get("sha"),str): raise ValueError("unconfirmed health report")

def isolation_ready_for_state(state):
    return os.name=="nt" and (state/"titan-queue.db").is_file()

def tick(state, token):
    now=time.time()
    previous=read(state,"remote-diagnostics-status.json")
    last=previous.get("attempt_at")
    wait=INTERVAL if previous.get("status")=="sent" else RETRY
    # A newly installed FLUX isolation check gets one immediate report even
    # if the previous standard heartbeat is recent. No repeated fast polling.
    isolation_ready=isolation_ready_for_state(state)
    isolation_path=state/"runtime-isolation-status.json"
    first_isolation=isolation_ready and read(state,"runtime-isolation-status.json").get("diagnostic_revision")!=5
    if type(last) in (int,float) and 0<=now-last<wait and not first_isolation: return False
    if first_isolation:factory_control.atomic_json(isolation_path,{"attempt_at":now,"status":"checking","diagnostic_revision":5})
    report_path=state/"remote-diagnostics-status.json"
    factory_control.atomic_json(report_path,{"attempt_at":now,"status":"sending"})
    try:
        envelope=encrypt(snapshot(state,now))
        # Optional bounded encrypted proof of the first real commercial candidate.
        try:
            import pilot_qualification
            proof=pilot_qualification.receipt(state,now)
            if proof is not None:envelope["pilot"]=encrypt(proof)
        except Exception:pass  # Optional proof must never suppress the health report.
        # Separate encrypted aggregate of the specifically selected conditioned pilot revisions.
        # No raw ZIP, path, key, digest or authorization is transmitted.
        try:
            import pilot_qualification
            batch=pilot_qualification.pilot_encryption_heartbeat(state,now)
            if batch is not None:envelope["pilot_revision_encryption"]=encrypt(batch)
        except Exception:pass
        try:
            import pilot_qualification
            groups=("product_quality","product_quality_next","product_quality_extra","product_quality_fourth","product_quality_fifth","product_quality_new","product_quality_new_next","product_quality_new_third","product_quality_new_fourth","product_quality_new_fifth","product_quality_new_sixth","product_quality_new_seventh","product_quality_new_eighth","product_quality_new_ninth","product_quality_new_tenth","product_quality_new_eleventh","product_quality_new_twelfth","product_quality_new_thirteenth","product_quality_new_fourteenth","product_quality_new_fifteenth","product_quality_new_sixteenth","product_quality_new_seventeenth","product_quality_new_eighteenth","product_quality_new_nineteenth","product_quality_new_twentieth","product_quality_new_twentyfirst","product_quality_new_twentysecond","product_quality_new_twentythird","product_quality_new_twentyfourth","product_quality_new_twentyfifth","product_quality_new_twentysixth","product_quality_new_twentyseventh","product_quality_new_twentyeighth","product_quality_new_twentyninth","product_quality_new_thirtieth","product_quality_new_thirtyfirst","product_quality_new_thirtysecond","product_quality_new_thirtythird","product_quality_new_thirtyfourth","product_quality_new_thirtyfifth","product_quality_new_thirtysixth","product_quality_new_thirtyseventh","product_quality_new_thirtyeighth","product_quality_new_thirtyninth","product_quality_new_fortieth","product_quality_new_fortyfirst","product_quality_new_fortysecond","product_quality_new_fortythird","product_quality_new_fortyfourth","product_quality_new_fortyfifth")
            # Keep latest proofs and rotate the historical cohorts; all local receipts remain intact.
            for group in sorted({len(groups)-1,int(now//INTERVAL)%(len(groups)-1),(int(now//INTERVAL)+1)%(len(groups)-1)}):
                key=groups[group]
                try:
                    quality=pilot_qualification.product_quality_snapshot(state,now,group)
                    if quality is not None:envelope[key]=encrypt(quality)
                except Exception:pass
        except Exception:pass
        try:
            import pilot_qualification
            stress=pilot_qualification.product_stress_snapshot(state,now)
            if stress is not None:envelope["product_stress"]=encrypt(stress)
        except Exception:pass
        try:
            import standalone_format
            standalone_proof=standalone_format.private_snapshot(state,now)
            if standalone_proof is not None:envelope["standalone_app"]=encrypt(standalone_proof)
        except Exception:pass
        try:
            import standalone_web
            web_proof=standalone_web.private_snapshot(state,now)
            if web_proof is not None:envelope["standalone_site"]=encrypt(web_proof)
        except Exception:pass
        try:
            import heritage_recovery
            heritage=heritage_recovery.public_snapshot(state,now)
            if heritage is not None:envelope["heritage_recipient"]=encrypt(heritage)
        except Exception:pass
        try:
            import heritage_recovery
            intake=heritage_recovery.intake_snapshot(state,now)
            if intake is not None:envelope["heritage_status"]=encrypt(intake)
        except Exception:pass
        try:
            import heritage_qualification
            quality=heritage_qualification.snapshot(state,now)
            if quality is not None:envelope["heritage_quality"]=encrypt(quality)
        except Exception:pass
        try:
            import heritage_baseline
            baseline=heritage_baseline.snapshot(state,now)
            if baseline is not None:envelope["heritage_baseline"]=encrypt(baseline)
        except Exception:pass
        try:
            import heritage_baseline
            prototypes=heritage_baseline.prototype_snapshot(state,now)
            if prototypes is not None:envelope["heritage_json_prototypes"]=encrypt(prototypes)
        except Exception:pass
        try:
            import heritage_extended
            extended=heritage_extended.snapshot(state,now)
            if extended is not None:envelope["heritage_extended"]=encrypt(extended)
        except Exception:pass
        try:
            import heritage_core_revision
            revised=heritage_core_revision.snapshot(state,now)
            if revised is not None:envelope["heritage_core_revision"]=encrypt(revised)
        except Exception:pass
        try:
            import legacy_titan_qualification
            legacy=legacy_titan_qualification.snapshot(state,now)
            if legacy is not None:envelope["legacy_titan_qualification"]=encrypt(legacy)
        except Exception:pass
        try:
            import build_apps
            proof=build_apps.ui_revision_snapshot(state,now)
            if proof is not None:envelope["product_revision"]=encrypt(proof)
        except Exception:pass
        try:
            import metier_deep
            proof=metier_deep.snapshot(state,now)
            if proof is not None:envelope["metier_deep_qualification"]=encrypt(proof)
        except Exception:pass
        try:
            import heritage_failure
            proof=heritage_failure.snapshot(state,now)
            if proof is not None:envelope["heritage_failure_diagnostics"]=encrypt(proof)
        except Exception:pass
        # Separate encrypted enum-only proof; no raw path, command line or
        # credential is transmitted. Only a verified FLUX shortcut can be repaired.
        if isolation_ready:
            try:
                from factory_desktop import runtime_isolation_check
                proof=runtime_isolation_check(state)
                envelope["isolation"]=encrypt(proof)
                factory_control.atomic_json(isolation_path,{"attempt_at":now,"diagnostic_revision":5,**proof})
            except Exception:pass
        try:
            review_history=design_review_snapshot(state,now)
            if review_history is not None:envelope["design_review"]=encrypt(review_history)
        except Exception:pass
        try:
            production_resource=production_resource_snapshot(state,now)
            if production_resource is not None:envelope["production_resource"]=encrypt(production_resource)
        except Exception:pass
        # Exact references to public catalogue rows, separately encrypted and
        # bounded. No extra GitHub call or additional model inference.
        try:
            for gap,proof in catalogue_gap_snapshots(state,now).items():
                envelope["catalogue_gap_"+gap]=encrypt(proof)
        except Exception:pass
        # Separate current offline commerce audit proof, aggregate data only.
        try:
            if commerce_audit_ready_for_state(state):
                envelope["commerce_audit"]=encrypt(commerce_audit_snapshot(state,now))
        except Exception:pass
        publish(envelope,token)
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

