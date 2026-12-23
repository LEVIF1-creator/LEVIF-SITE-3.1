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

def final_status(data, pid, started, now, result):
    """Do not mistake a caught stage failure for a successful worker exit."""
    try:
        report = json.loads((data / "integrated-cycle.json").read_text(encoding="utf-8-sig"))
        stamp = float(report["updated_at"])
        cycle_start = float(report["started_at"])
        if report["pid"] != pid or not started <= cycle_start <= stamp <= now:
            raise ValueError("unrelated cycle")
        phase = report["phase"]
        stages = report["stages"]
        if report["current_stage"] is not None or not isinstance(stages, dict):
            raise ValueError("unfinished cycle")
        if phase == "paused_low_disk" and not stages and result == 0:
            return "paused_low_disk", 0, {}
        expected = {"design_and_build", "production", "inventory_and_publication",
                    "storage", "commerce_tests", "sales_preparation", "capacity"}
        if phase not in ("cycle_finished", "paused") or set(stages) != expected:
            raise ValueError("incomplete terminal report")
        states = {name: stage["status"] for name, stage in stages.items()}
        if any(state not in ("returned", "paused", "failed") for state in states.values()):
            raise ValueError("stage still running")
        failed = sorted(name for name, state in states.items() if state == "failed")
        if failed:
            return "cycle_failed", result or 1, {"reason": "stage_failed", "failed_stages": failed}
        if result != 0:
            return "cycle_failed", result, {"reason": "worker_exit"}
        return phase, 0, {}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return "cycle_failed", result or 1, {"reason": "worker_exit" if result else "terminal_report_unverified"}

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
            pid = child.pid
    except OSError as exc:
        status(data, "launch_failed", error=type(exc).__name__, exit_code=1, **revision)
        return 1
    phase, result, detail = final_status(data, pid, started, time.time(), result)
    status(data, phase, exit_code=result, **revision, **detail)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    args = parser.parse_args()
    if os.name=="nt":
        import python_runtime
        delegated=python_runtime.handoff(args.data,ROOT,Path(__file__),sys.argv[1:])
        if delegated is not None:raise SystemExit(delegated)
    raise SystemExit(run(args.data))
