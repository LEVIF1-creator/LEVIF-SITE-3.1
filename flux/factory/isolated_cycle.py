"""One isolated cycle, with explicit synchronization and non-destructive stall reporting."""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import factory_control
import runtime_isolation

ROOT = Path(__file__).resolve().parents[2]

def status(data, phase, **fields):
    factory_control.atomic_json(data / "runner-status.json", {
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "phase": phase, **fields})

def progress(data, pid, started, now):
    try:
        report = json.loads((data / "integrated-cycle.json").read_text(encoding="utf-8-sig"))
        stamp = float(report["updated_at"])
        if report["pid"] == pid and started <= stamp <= now:
            stage = report.get("current_stage")
            latest = stamp
            source = "integrated-cycle"
            detail = None
            # Only evidence from this process and current stage can extend freshness.
            subfile = {"design_and_build": "design-status", "production": "family-status"}.get(stage)
            if subfile:
                try:
                    sub = json.loads((data / (subfile + ".json")).read_text(encoding="utf-8-sig"))
                    sub_stamp = float(sub["updated_at"])
                    if sub["pid"] == pid and stamp <= sub_stamp <= now:
                        latest = sub_stamp
                        source = subfile
                        if stage == "design_and_build":
                            detail = sub.get("step")
                        else:
                            families = sub.get("families", {})
                            if isinstance(families, dict):
                                detail = ", ".join(sorted(k for k, v in families.items()
                                    if isinstance(v, dict) and v.get("status") in ("completed", "failed")))
                except (OSError, ValueError, TypeError, KeyError):
                    pass
            return {"stage": stage, "stage_age_seconds": round(now-stamp),
                    "progress_age_seconds": round(now-latest), "progress_source": source,
                    "progress_detail": detail, "suspected_stall": now-latest > 5400}
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return {"stage": None, "stage_age_seconds": round(max(0, now-started)),
            "suspected_stall": now-started > 5400}

def run(data):
    data = Path(data).resolve()
    data.mkdir(parents=True, exist_ok=True)
    status(data, "synchronizing")
    try:
        revision = runtime_isolation.sync(ROOT)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        status(data, "sync_blocked", error=type(exc).__name__, exit_code=1)
        return 1
    started = time.time()
    env = dict(os.environ, FLUX_TITAN_DATA=str(data), PYTHONDONTWRITEBYTECODE="1")
    try:
        with subprocess.Popen([sys.executable, str(ROOT / "flux/factory/factory.py"),
                               "--progressive"], cwd=ROOT, env=env) as child:
            while child.poll() is None:
                status(data, "running", pid=child.pid, **revision,
                       **progress(data, child.pid, started, time.time()))
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
            result = child.returncode
    except OSError as exc:
        status(data, "launch_failed", error=type(exc).__name__, exit_code=1, **revision)
        return 1
    status(data, "cycle_finished" if result == 0 else "cycle_failed", exit_code=result, **revision)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.data))
