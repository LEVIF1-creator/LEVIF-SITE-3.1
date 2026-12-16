"""Offline commercial audit. Does not access Stripe or activate checkout."""
import argparse
import io
import json
import pathlib
import sys
import time
import unittest

ROOT=pathlib.Path(__file__).resolve().parent

def audit():
    start=time.monotonic()
    suite=unittest.defaultTestLoader.discover(str(ROOT),pattern="test_*.py",top_level_dir=str(ROOT))
    result=unittest.TextTestRunner(stream=io.StringIO(),verbosity=0).run(suite)
    return {
        "tests_run":result.testsRun,
        "failures":[str(t) for t,_ in result.failures],
        "errors":[str(t) for t,_ in result.errors],
        "skipped":[str(t) for t,_ in result.skipped],
        "offline_tests_passed":result.wasSuccessful() and result.testsRun>0 and not result.skipped,
        "duration_seconds":round(time.monotonic()-start,3),
        "live_checkout_verified":False,
        "live_delivery_verified":False,
        "commercial_activation":False
    }

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=pathlib.Path)
    args=p.parse_args()
    report=audit()
    data=json.dumps(report,indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        tmp=args.report.with_suffix(".tmp")
        tmp.write_text(data,encoding="utf8")
        tmp.replace(args.report)
    print(data)
    sys.exit(0 if report["offline_tests_passed"] else 1)
