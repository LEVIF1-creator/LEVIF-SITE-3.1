"""Persistent advisory queue for FLUX TITAN; never executes agent output."""
import argparse
import sqlite3
import time
from pathlib import Path
import local_runner

def connect(path):
    db = sqlite3.connect(path, timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, agent TEXT NOT NULL, model TEXT NOT NULL, task TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0, lease INTEGER, result TEXT)")
    return db

def enqueue(db, agent, model, task):
    if agent not in local_runner.agents() or not model or not task or len(task)>16000:
        raise ValueError("Invalid job")
    with db:
        return db.execute("INSERT INTO jobs(agent,model,task) VALUES(?,?,?)",(agent,model,task)).lastrowid

def work_once(db):
    now = int(time.time())
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("UPDATE jobs SET status=CASE WHEN attempts>=3 THEN 'failed' ELSE 'pending' END, lease=NULL WHERE status='running' AND lease<?",(now,))
        job = db.execute("SELECT id,agent,model,task,attempts FROM jobs WHERE status='pending' AND attempts<3 ORDER BY CASE WHEN agent='planner' AND task LIKE 'FLUX TITAN lot %' THEN 0 ELSE 1 END,id LIMIT 1").fetchone()
        if job:
            db.execute("UPDATE jobs SET status='running',attempts=attempts+1,lease=? WHERE id=?",(now+900,job[0]))
        db.commit()
    except Exception:
        db.rollback()
        raise
    if not job:
        return False
    ident,agent,model,task,attempts = job
    try:
        result = local_runner.run(agent,model,task)
        status = "review_required"
    except Exception as exc:
        result = type(exc).__name__
        status = "failed" if attempts+1>=3 else "pending"
    with db:
        db.execute("UPDATE jobs SET status=?,result=?,lease=NULL WHERE id=? AND status='running' AND attempts=?",(status,result,ident,attempts+1))
    return True

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",default=str(Path(__file__).with_name("queue.sqlite3")))
    sub=p.add_subparsers(dest="command",required=True)
    add=sub.add_parser("add")
    add.add_argument("agent")
    add.add_argument("model")
    add.add_argument("task")
    sub.add_parser("once")
    sub.add_parser("status")
    args=p.parse_args()
    with connect(args.db) as db:
        if args.command=="add":
            print(enqueue(db,args.agent,args.model,args.task))
        elif args.command=="once":
            print(work_once(db))
        else:
            print(db.execute("SELECT status,COUNT(*) FROM jobs GROUP BY status").fetchall())
if __name__=="__main__":
    main()
