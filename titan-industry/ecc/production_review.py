"""Queue advisory reviews of actual registered generator scripts, without executing them."""
import argparse
import hashlib
import json
from pathlib import Path
import supervisor
from industry_inventory import inventory

def submit(root, db, model):
    root=Path(root).resolve()
    count=0
    # Prioritize missing specifications over historical generator reviews.
    registry=json.loads((root/"production-queue.json").read_text(encoding="utf-8"))
    for lot in registry["lots"]:
        if lot.get("python_status")!="awaiting distinct specifications":
            continue
        for batch in range(1,9):
            task=("FLUX TITAN lot "+lot["id"]+" batch "+str(batch)+": propose 6 distinct, useful Python automation specifications with inputs, outputs, edge cases and expected tests. Avoid generic renamed formulas and existing catalogue duplicates. Advisory only; do not claim qualification or execute code.")
            if not db.execute("SELECT 1 FROM jobs WHERE agent=? AND model=? AND task=?",("planner",model,task)).fetchone():
                supervisor.enqueue(db,"planner",model,task)
                count+=1
    # Feed completed plans into a separate implementation review, not shell execution.
    plans=db.execute("SELECT id,task,result FROM jobs WHERE agent='planner' AND status='review_required' AND task LIKE 'FLUX TITAN lot %' AND model=?",(model,)).fetchall()
    for ident,original,result in plans:
        task=("FLUX TITAN implementation review for plan "+str(ident)+". Identify duplicates, missing tests and implementation defects. Return proposed Python code and test cases as text only. Never execute.\n"+original+"\n"+(result or "")[:12000])
        if not db.execute("SELECT 1 FROM jobs WHERE agent=? AND model=? AND task=?",("python-reviewer",model,task)).fetchone():
            supervisor.enqueue(db,"python-reviewer",model,task)
            count+=1
    # Route failed real builds to diagnostic review; never execute model output.
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='builds'").fetchone():
        for lot_id,lane,attempts in db.execute("SELECT lot,lane,attempts FROM builds WHERE status='failed'").fetchall():
            if lane not in ("python","web") or not lot_id.isdigit():
                continue
            script=root/(("package" if lane=="python" else "sites")+lot_id+".py")
            if not script.is_file():
                continue
            data=script.read_bytes()
            detail=""
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='build_diagnostics'").fetchone():
                failure=db.execute("SELECT detail FROM build_diagnostics WHERE lot=? AND lane=? AND attempt=?",(lot_id,lane,attempts)).fetchone()
                if failure:
                    detail=failure[0]
            task=("Diagnose failed FLUX generator "+lot_id+"/"+lane+" attempt "+str(attempts)+". Failure: "+detail+". Propose a minimal correction and regression tests; do not execute or publish. SHA256: "+hashlib.sha256(data).hexdigest()+"\n"+data.decode("utf-8")[:12000])
            if not db.execute("SELECT 1 FROM jobs WHERE agent=? AND model=? AND task=?",("build-error-resolver",model,task)).fetchone():
                supervisor.enqueue(db,"build-error-resolver",model,task)
                count+=1
    for row in inventory(root):
        if row.get("artifact") or not row["script_present"]:
            continue
        p=(root/row["script"]).resolve()
        data=p.read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        task="Review generator for functional correctness and duplicate risks. Advisory only. SHA256: "+digest+"\n"+data.decode("utf-8")[:14000]
        if db.execute("SELECT 1 FROM jobs WHERE agent=? AND model=? AND task=?",("code-reviewer",model,task)).fetchone():
            continue
        supervisor.enqueue(db,"code-reviewer",model,task)
        count+=1
    return count

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("db")
    p.add_argument("model")
    a=p.parse_args()
    with supervisor.connect(a.db) as db:
        print(json.dumps({"queued":submit(a.root,db,a.model)}))
