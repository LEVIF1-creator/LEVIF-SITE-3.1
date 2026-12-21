"""Conservative continuous advisory worker; yields while RIKO or another model is loaded."""
import argparse
import logging
import signal
import threading
import supervisor
from resource_lock import reservation
from pathlib import Path
import local_runner
from production_review import submit
from quality_gate import stage_registered
import json

STOP = threading.Event()
def stop(*args):
    STOP.set()

def available(model):
    # Permit reuse of the requested resident model, but defer other models.
    # This is a conservative heuristic, not a cross-factory reservation.
    return all(m.get("name")==model for m in local_runner.request("/api/ps").get("models", []))

def production_once(root, destination, db):
    """Only registered ready lanes without artifacts; persist attempts before work."""
    q=json.loads((Path(root)/"production-queue.json").read_text(encoding="utf-8"))
    db.execute("CREATE TABLE IF NOT EXISTS builds (lot TEXT, lane TEXT, attempts INTEGER NOT NULL, status TEXT NOT NULL, PRIMARY KEY(lot,lane))")
    for lot in q["lots"]:
        for lane,meta in lot["lanes"].items():
            if lane not in ("python","web") or meta.get("artifact") or meta.get("status",lot.get("status"))!="ready" or not meta.get("script"):
                continue
            key=(lot["id"],lane)
            row=db.execute("SELECT attempts,status FROM builds WHERE lot=? AND lane=?",key).fetchone()
            if row and (row[0]>=3 or row[1]=="staged"):
                continue
            with db:
                db.execute("INSERT INTO builds VALUES(?,?,1,'running') ON CONFLICT(lot,lane) DO UPDATE SET attempts=attempts+1,status='running'",key)
            try:
                stage_registered(root,destination,*key)
                status="staged"
            except Exception as exc:
                logging.exception("Generator or quality gate failed: %s/%s",*key)
                status="failed"
                # Persist actionable failure context for the existing ECC reviewer.
                with db:
                    db.execute("CREATE TABLE IF NOT EXISTS build_diagnostics (lot TEXT,lane TEXT,attempt INTEGER,detail TEXT,PRIMARY KEY(lot,lane,attempt))")
                    attempt=db.execute("SELECT attempts FROM builds WHERE lot=? AND lane=?",key).fetchone()[0]
                    db.execute("INSERT OR REPLACE INTO build_diagnostics VALUES(?,?,?,?)",(*key,attempt,(type(exc).__name__+": "+str(exc))[:2000]))
            with db:
                db.execute("UPDATE builds SET status=? WHERE lot=? AND lane=?",(status,*key))
            return True
    return False

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True)
    p.add_argument("--shared-lock",required=True)
    p.add_argument("--riko-priority-file",required=True)
    p.add_argument("--interval",type=int,default=30)
    p.add_argument("--model",required=True)
    p.add_argument("--staging",required=True)
    p.add_argument("--industry-root",default=str(Path(__file__).resolve().parent.parent))
    a=p.parse_args()
    if a.interval<10:
        p.error("Minimum interval: 10 seconds")
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
    signal.signal(signal.SIGINT,stop)
    signal.signal(signal.SIGTERM,stop)
    
    if len(local_runner.agents()) != 72:
        p.error("Expected complete pinned ECC inventory (72 agents)")
    Path(a.db).resolve().parent.mkdir(parents=True,exist_ok=True)
    db=supervisor.connect(a.db)
    try:
        while not STOP.is_set():
            try:
                with reservation(str(Path(a.db).resolve())+".build-lock", "FLUX") as build_lock:
                    if build_lock:
                        production_once(a.industry_root,a.staging,db)
                submit(a.industry_root,db,a.model)
                pending=db.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('pending','running')").fetchone()[0]
                if pending and not Path(a.riko_priority_file).exists() and a.model in {m["name"] for m in local_runner.request("/api/tags").get("models",[])}:
                    with reservation(a.shared_lock, 'FLUX') as acquired:
                        if acquired and not Path(a.riko_priority_file).exists() and available(a.model):
                            supervisor.work_once(db)
            except Exception as exc:
                logging.warning("Worker deferred: %s",type(exc).__name__)
            STOP.wait(a.interval)
    finally:
        db.close()
if __name__=="__main__":
    main()
