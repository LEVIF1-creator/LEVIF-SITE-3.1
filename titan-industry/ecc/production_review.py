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
    for row in inventory(root):
        if not row["script_present"]:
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
