"""Persistent production tasks. Only real generator specifications are admitted."""
import hashlib,json,sqlite3,time,secrets,os
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

_CYCLE_OWNER=ContextVar('titan_cycle_owner',default=None)

@contextmanager
def cycle_owner(state,lock):
    """Only factory.main after acquiring its OS cycle lock.

    The owner holds the lock for the entire in-process worker wave including
    archive promotion and DB finish. Child fixture processes only use staging.
    Old/untagged leases are not eligible for expedited recovery.
    """
    lock_path=Path(state).resolve()/'cycle.lock'
    if lock.closed or Path(lock.name).resolve()!=lock_path:
        raise ValueError('cycle lock receipt required')
    # A second dedicated OS lock is the receipt for *tagged* in-process
    # claims. Even callers with an unrelated open cycle.lock cannot reclaim
    # another tagged owner while that owner and its threads are alive.
    owner_path=lock_path.parent/"claim-owner.lock"
    if owner_path.is_symlink() or owner_path.resolve()!=owner_path or (owner_path.exists() and getattr(owner_path.lstat(),"st_file_attributes",0)&0x400):
        raise ValueError("unsafe claim lock")
    with owner_path.open("a+b") as owner_lock:
        owner_lock.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(owner_lock.fileno(),msvcrt.LK_NBLCK,1)
        elif os.name=="posix":
            import fcntl
            fcntl.flock(owner_lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        else:raise OSError("unsupported claim lock platform")
        token=_CYCLE_OWNER.set((str(lock_path.parent/'titan-queue.db'),secrets.token_hex(16),lock,owner_lock))
        try:yield
        finally:_CYCLE_OWNER.reset(token)

def _owner(db):
    current=_CYCLE_OWNER.get()
    if current is None or current[2].closed or current[3].closed:return None
    database=next((r[2] for r in db.execute('PRAGMA database_list') if r[1]=='main'),'')
    return current[1] if database and Path(database).resolve()==Path(current[0]) else None

def recover_interrupted(db):
    """Only previous in-process thread claims under the same OS lock contract.

    No PID guesses, no wall-clock expiry bypass for legacy/external claims,
    no resetting attempt limits. A prior owner cannot still promote or finish
    a task while the new exclusive lock holder executes this transaction.
    """
    owner=_owner(db)
    if owner is None:return {'requeued':0,'review':0}
    with db:
        pending=db.execute("UPDATE titan_tasks SET state='pending',lease_token=NULL,lease_until=0,cycle_owner=NULL,error='worker_interrupted' WHERE state='running' AND cycle_owner IS NOT NULL AND cycle_owner<>? AND attempts<5",(owner,)).rowcount
        exhausted=db.execute("UPDATE titan_tasks SET state='review',lease_token=NULL,lease_until=0,cycle_owner=NULL,error='worker_interrupted' WHERE state='running' AND cycle_owner IS NOT NULL AND cycle_owner<>? AND attempts>=5",(owner,)).rowcount
    return {'requeued':pending,'review':exhausted}

TARGET=3_500_000
def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS titan_tasks(
      id TEXT PRIMARY KEY, spec TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
      attempts INTEGER NOT NULL DEFAULT 0, lease_until REAL NOT NULL DEFAULT 0,
      lease_token TEXT, artifact_sha256 TEXT, error TEXT)""")
    if "retry_after" not in {r[1] for r in db.execute("PRAGMA table_info(titan_tasks)")}:
        db.execute("ALTER TABLE titan_tasks ADD COLUMN retry_after REAL NOT NULL DEFAULT 0")
    if "cycle_owner" not in {r[1] for r in db.execute("PRAGMA table_info(titan_tasks)")}:
        db.execute("ALTER TABLE titan_tasks ADD COLUMN cycle_owner TEXT")
    db.execute("CREATE INDEX IF NOT EXISTS titan_task_state ON titan_tasks(state,lease_until,id)")
    db.execute("CREATE INDEX IF NOT EXISTS titan_task_digest ON titan_tasks(state,artifact_sha256)")
    db.commit()
def enqueue(db,spec):
    required=("generator","generator_version","functional_contract","inputs","outputs","acceptance_tests")
    if not isinstance(spec,dict) or any(not spec.get(k) for k in required):
        raise ValueError("incomplete functional specification")
    # Titles, occupation labels and marketing copy cannot create distinct tasks.
    canonical=json.dumps({k:spec[k] for k in required},sort_keys=True,separators=(",",":"),ensure_ascii=False)
    key=hashlib.sha256(canonical.encode()).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO titan_tasks(id,spec) VALUES(?,?)",(key,canonical))
    return key
def claim(db,limit=20,lease_seconds=1800,exclude_generators=(),thread_owned=False):
    limit=max(1,min(100,int(limit)))
    now=time.time()
    token=secrets.token_hex(16)
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE titan_tasks SET state='pending',lease_token=NULL,cycle_owner=NULL WHERE state='running' AND lease_until<=? AND attempts<5",(now,))
        db.execute("UPDATE titan_tasks SET state='review',lease_token=NULL,cycle_owner=NULL WHERE state='running' AND lease_until<=? AND attempts>=5",(now,))
        excluded=tuple(dict.fromkeys(exclude_generators))
        if any(not isinstance(value,str) or not value or len(value)>80 for value in excluded):raise ValueError("invalid excluded generator")
        predicate=""
        if excluded:
            predicate=" AND COALESCE(CASE WHEN json_valid(spec) THEN json_extract(spec,'$.generator') END,'') NOT IN ("+",".join("?" for _ in excluded)+")"
        rows=db.execute("SELECT id,spec FROM titan_tasks WHERE state='pending' AND attempts<5 AND retry_after<=?"+predicate+" ORDER BY attempts,id LIMIT ?",(now,*excluded,limit)).fetchall()
        db.executemany("UPDATE titan_tasks SET state='running',attempts=attempts+1,lease_until=?,lease_token=?,cycle_owner=? WHERE id=?",[(now+lease_seconds,token,_owner(db) if thread_owned else None,r[0]) for r in rows])
    return [{"id":r[0],"spec":json.loads(r[1]),"lease_token":token} for r in rows]
def finish(db,key,token,digest=None,error=None,retry_delay=0):
    if digest is not None and (len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest)):
        raise ValueError("invalid archive digest")
    with db:
        cur=db.execute("""UPDATE titan_tasks SET state=CASE WHEN ? IS NOT NULL THEN 'built' WHEN attempts>=5 THEN 'review' ELSE 'pending' END,
        artifact_sha256=?,error=?,lease_token=NULL,lease_until=0,cycle_owner=NULL,retry_after=? WHERE id=? AND lease_token=? AND state='running' AND lease_until>?""",
        (digest,digest,error,0 if digest else time.time()+max(0,min(3600,retry_delay)),key,token,time.time()))
    return cur.rowcount==1
def metrics(db):
    return {"target":TARGET,"tasks":dict(db.execute("SELECT state,count(*) FROM titan_tasks GROUP BY state")),"commercially_qualified":None}

def due_counts(db,exclude_generators=(),now=None):
    """Read-only bounded census: inspect up to 1000 indexed rows per state.

    If a state is saturated, counts are lower bounds within the sample, not
    the exact queue size. This does not touch the claim predicate or order.
    """
    now=time.time() if now is None else now
    excluded=tuple(dict.fromkeys(exclude_generators))
    predicate=(" AND COALESCE(CASE WHEN json_valid(spec) THEN json_extract(spec,'$.generator') END,'') NOT IN ("+",".join("?" for _ in excluded)+")") if excluded else ""
    limited="(SELECT state,attempts,lease_until,retry_after,spec FROM titan_tasks WHERE state=? LIMIT 1000)"
    def count(state,where="1",args=()):
        return db.execute("SELECT count(*) FROM "+limited+" WHERE "+where,(state,*args)).fetchone()[0]
    due="attempts<5 AND retry_after<=?"
    expired=due+" AND lease_until<=?"
    due_count=count("pending",due,(now,))+count("running",expired,(now,now))
    claim_count=count("pending",due+predicate,(now,*excluded))+count("running",expired+predicate,(now,now,*excluded))
    review=count("review")
    sampled=any(count(state)==1000 for state in ("pending","running")) or review==1000
    return {"due":min(1000,due_count),"claimable":min(1000,claim_count),
            "retry_wait":count("pending","attempts<5 AND retry_after>?",(now,)),
            "review":review,"running":count("running","lease_until>?",(now,)),
            "sampled":sampled}
