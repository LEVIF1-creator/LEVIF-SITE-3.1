"""Offline commercial audit. Does not access real Stripe, GitHub or Make."""
import argparse
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT=pathlib.Path(__file__).resolve().parent
# Explicit suite, not a wildcard that could execute an unrelated/network test.
NODE_TESTS=(
    "test_encrypted_archive_v12.mjs","test_encrypted_cli_v14.mjs",
    "test_encrypted_staging_v13.mjs","test_encrypted_staging_large_v16.mjs",
    "test_verified_transport_v16.mjs","test_verify_archive_key_v16.mjs",
    "test_stripe_test_reader_v16.mjs","test_encrypted_existing_order.mjs",
    "test_github_release_remote_v16.mjs","test_release_transport_v16.mjs",
    "test_publish_encrypted_batch.mjs","test_publish_encrypted_cli_v16.mjs",
    "test_local_download_http_v17.mjs","test_consent_v17.mjs",
    "test_release_registry_v17.mjs","test_catalogue_scale_v18.mjs",
    "test_preview_delivery_v22.mjs","test_titan_candidate_view.mjs",
)
# These three optional tests are intended for a real disposable PostgreSQL
# recipe. PC audit must not inherit credentials or connect to its database.
DATABASE_TESTS=frozenset((
    "PostgreSQL real migrations and adapter integration",
    "PostgreSQL real schema and registry constraints",
    "100k synthetic products: exact pagination, filters and plan indexes in isolated PostgreSQL",
))
EXTERNAL_SUITE_TESTS=("test_catalogue.mjs","test_blob_transfer.mjs")
SAFE_ENV=frozenset(("PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC",
                    "HOME","USERPROFILE","LOCALAPPDATA","SYSTEMDRIVE"))
NODE_TIMEOUT_SECONDS=90

def tap_summary(output):
    """Treat absent/malformed TAP or any unexpected skip as a failed audit."""
    values={}
    for name in ("tests","pass","fail","cancelled","skipped","todo"):
        matches=re.findall(r"^# "+name+r" ([0-9]+)\s*$",output,re.MULTILINE)
        if len(matches)!=1:return None
        values[name]=int(matches[0])
    skipped=re.findall(r"^ok [0-9]+ - (.+?) # SKIP(?: .*)?$",output,re.MULTILINE)
    values["complete"]=(values["pass"]>0 and values["fail"]==0 and
        values["cancelled"]==0 and values["todo"]==0 and
        values["tests"]==values["pass"]+values["skipped"] and
        values["skipped"]==len(DATABASE_TESTS)==len(skipped) and
        set(skipped)==DATABASE_TESTS)
    return values

def private_test_root(path=None):
    """Dummy fixtures and temporary plaintext must never enter a checkout."""
    root=pathlib.Path(path or tempfile.gettempdir()).absolute()
    if root.resolve()!=root or any((p/".git").exists() for p in (root,*root.parents)):
        raise ValueError("private audit temporary directory required")
    root.mkdir(parents=True,exist_ok=True)
    if root.resolve()!=root or not root.is_dir():
        raise ValueError("private audit temporary directory required")
    return root

def local_node_audit(root=ROOT,private_temp=None):
    result={"node_status":"unavailable","node_tests_run":0,"node_tests_passed":0,
            "node_tests_skipped":0,"node_database_tests_not_run":len(DATABASE_TESTS),
            "offline_node_tests_passed":False,"node_external_suites_not_run":list(EXTERNAL_SUITE_TESTS)}
    node=shutil.which("node")
    if not node:return result
    paths=[root/"vercel"/name for name in NODE_TESTS]
    if any(not p.is_file() for p in paths):
        result["node_status"]="suite_incomplete";return result
    try:
        # No Stripe/GitHub/Make/PostgreSQL credentials, NODE_OPTIONS or proxy
        # inherited from the worker. Reviewed fixtures inject fake remotes and
        # use loopback HTTP only; the database tests must skip deliberately.
        env={k:v for k,v in os.environ.items() if k.upper() in SAFE_ENV}
        with tempfile.TemporaryDirectory(prefix="flux-commerce-audit-",dir=private_test_root(private_temp)) as tmp:
            env.update(TEMP=tmp,TMP=tmp,TMPDIR=tmp)
            proc=subprocess.run([node,"--test","--test-concurrency=1","--test-reporter=tap",
                *map(str,paths)],cwd=root,env=env,capture_output=True,encoding="utf-8",
                errors="replace",timeout=NODE_TIMEOUT_SECONDS,check=False)
        counts=tap_summary(proc.stdout)
        if counts is None:
            result["node_status"]="invalid_result";return result
        passed=proc.returncode==0 and counts["complete"]
        result.update(node_status="passed" if passed else "failed",
            node_tests_run=counts["tests"],node_tests_passed=counts["pass"],
            node_tests_skipped=counts["skipped"],offline_node_tests_passed=passed)
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        # Never output child logs/paths/credentials. Retain the failed state.
        result["node_status"]="deferred"
    return result

def audit(private_temp=None):
    start=time.monotonic()
    suite=unittest.defaultTestLoader.discover(str(ROOT),pattern="test_*.py",top_level_dir=str(ROOT))
    result=unittest.TextTestRunner(stream=io.StringIO(),verbosity=0).run(suite)
    python_passed=result.wasSuccessful() and result.testsRun>0 and not result.skipped
    node_result=local_node_audit(private_temp=private_temp)
    return {
        "tests_run":result.testsRun,
        "failures":[str(t) for t,_ in result.failures],
        "errors":[str(t) for t,_ in result.errors],
        "skipped":[str(t) for t,_ in result.skipped],
        "offline_python_tests_passed":not not python_passed,
        **node_result,
        "offline_tests_passed":bool(python_passed and node_result["offline_node_tests_passed"]),
        "duration_seconds":round(time.monotonic()-start,3),
        "live_checkout_verified":False,
        "live_delivery_verified":False,
        "commercial_activation":False
    }

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=pathlib.Path)
    p.add_argument("--private-temp",type=pathlib.Path)
    p.add_argument("--fingerprint")
    args=p.parse_args()
    if args.fingerprint and not re.fullmatch(r"[a-f0-9]{64}",args.fingerprint):
        p.error("invalid source fingerprint")
    report=audit(args.private_temp)
    if args.fingerprint:report["source_fingerprint"]=args.fingerprint
    data=json.dumps(report,indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        tmp=args.report.with_suffix(".tmp")
        tmp.write_text(data,encoding="utf8")
        tmp.replace(args.report)
    print(data)
    sys.exit(0 if report["offline_tests_passed"] else 1)
