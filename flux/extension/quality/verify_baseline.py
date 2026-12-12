#!/usr/bin/env python3
"""Verify historical Git blobs against the immutable baseline. Read-only."""
import argparse
import json
import subprocess
from pathlib import Path

def verify(root, baseline, ref):
    raw = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "-z", ref])
    actual = {}
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, kind, sha = meta.decode().split()
        actual[path.decode("utf-8")] = (mode, sha)
    expected = {e["path"]: (e["mode"], e["sha"]) for e in baseline["entries"] if e["type"] != "tree"}
    missing = sorted(expected.keys() - actual.keys())
    changed = sorted(p for p in expected.keys() & actual.keys() if expected[p] != actual[p])
    added = sorted(actual.keys() - expected.keys())
    outside = [p for p in added if not p.startswith("flux/extension/")]
    return {"missing": missing, "changed": changed, "added": added, "outside_scope": outside,
            "passed": not (missing or changed or outside)}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", default=".")
    p.add_argument("--ref", default="HEAD")
    args = p.parse_args()
    baseline = json.loads((Path(__file__).resolve().parents[1] / "inventory/baseline.json").read_text(encoding="utf-8"))
    report = verify(args.root, baseline, args.ref)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["passed"] else 1)
