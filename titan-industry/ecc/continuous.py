"""Conservative continuous advisory worker; yields while RIKO or another model is loaded."""
import argparse
import logging
import signal
import threading
import supervisor
from resource_lock import reservation
from pathlib import Path
import local_runner

STOP = threading.Event()
def stop(*args):
    STOP.set()

def available():
    # Fail closed if local Ollama is unavailable or any model is resident.
    # This is a conservative heuristic, not a cross-factory reservation.
    return not local_runner.request("/api/ps").get("models", [])

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True)
    p.add_argument("--shared-lock",required=True)
    p.add_argument("--riko-priority-file",required=True)
    p.add_argument("--interval",type=int,default=30)
    a=p.parse_args()
    if a.interval<10:
        p.error("Minimum interval: 10 seconds")
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
    signal.signal(signal.SIGINT,stop)
    signal.signal(signal.SIGTERM,stop)
    db=supervisor.connect(a.db)
    try:
        while not STOP.is_set():
            try:
                pending=db.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('pending','running')").fetchone()[0]
                if pending and not Path(a.riko_priority_file).exists():
                    with reservation(a.shared_lock, 'FLUX') as acquired:
                        if acquired and not Path(a.riko_priority_file).exists() and available():
                            supervisor.work_once(db)
            except Exception as exc:
                logging.warning("Worker deferred: %s",type(exc).__name__)
            STOP.wait(a.interval)
    finally:
        db.close()
if __name__=="__main__":
    main()
