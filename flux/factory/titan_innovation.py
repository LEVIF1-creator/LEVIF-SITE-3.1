"""Private business-needs intake. Ideas never count as manufactured products."""
import hashlib,json,re
from titan_intelligence import compile_rule,compile_aggregate,compile_integrity,compile_allocation
def compile_curated(spec):
    from build_utilities import CURATED_WORKFLOWS
    name=spec["workflow"]
    if not isinstance(name,str) or name not in CURATED_WORKFLOWS:raise ValueError("unknown curated workflow")
    return CURATED_WORKFLOWS[name]

COMPILERS={'curated':compile_curated,'rule':compile_rule,'aggregate':compile_aggregate,'integrity':compile_integrity,'allocation':compile_allocation}
FIELDS={'curated':('workflow',),'rule':('identifier','actual','threshold','operator'),'aggregate':('identifier','actual','threshold'),'integrity':('identifier','required','quantity','unit','declared'),'allocation':('identifier','resource','available','requested','priority')}

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS innovation_needs(
    id TEXT PRIMARY KEY, contract TEXT NOT NULL, evidence TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'review_required')""")
    db.commit()

def intake(db,need):
    init(db)
    kind=need["kind"]
    if kind not in COMPILERS:raise ValueError("unsupported design family")
    evidence=need["evidence"]
    if not isinstance(evidence,str) or not evidence.strip() or len(evidence)>500:raise ValueError("evidence required")
    fields={k:need[k] for k in FIELDS[kind]}
    compiler=COMPILERS[kind]
    compiler(fields)
    canonical=json.dumps({"kind":kind,**fields},sort_keys=True,separators=(",",":"))
    key=hashlib.sha256(canonical.encode()).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO innovation_needs(id,contract,evidence) VALUES(?,?,?)",(key,canonical,evidence))
    return key

def metrics(db,state=None,programs=None):
    """Count verified new innovation archives, never curated duplicates or prototypes."""
    from pathlib import Path
    init(db)
    result={"needs":dict(db.execute("SELECT status,count(*) FROM innovation_needs GROUP BY status")),
            "manufactured_products":0,"verified_experimental_archives":0}
    if state is None:
        return result
    import titan_queue
    titan_queue.init(db)
    root=Path(state)
    built={row[0] for row in db.execute("SELECT artifact_sha256 FROM titan_tasks WHERE state='built'")}
    for sku in (programs or {}):
        if not sku.startswith("FLUX-PY-INNOV-"):
            continue
        path=root/"output"/"utilities"/(sku+".zip")
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() in built:
            result["manufactured_products"]+=1
    db.execute("CREATE TABLE IF NOT EXISTS experimental_builds(sku TEXT PRIMARY KEY,digest TEXT NOT NULL)")
    for sku,digest in db.execute("SELECT sku,digest FROM experimental_builds"):
        if not re.fullmatch(r"FLUX-EXPERIMENT-[A-F0-9]{64}",sku):
            continue
        path=root/"experimental"/(sku+".zip")
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:
            result["verified_experimental_archives"]+=1
    return result

def import_needs(db,path,limit=100):
    """Bounded ingestion of private JSONL observations; never auto-approve designs."""
    from pathlib import Path
    path=Path(path)
    if not path.is_file():return {"accepted":0,"rejected":0}
    init(db)
    db.execute("CREATE TABLE IF NOT EXISTS innovation_cursor(path TEXT PRIMARY KEY, offset INTEGER NOT NULL)")
    key=str(path.resolve())
    row=db.execute("SELECT offset FROM innovation_cursor WHERE path=?",(key,)).fetchone()
    offset=row[0] if row else 0
    accepted=rejected=0
    with path.open("rb") as f:
        if path.stat().st_size<offset:raise ValueError("append-only intake truncated")
        f.seek(offset)
        for _ in range(min(1000,max(1,limit))):
            line=f.readline(65537)
            if not line:break
            if len(line)>65536:raise ValueError("oversized intake record")
            if not line.endswith(b"\n"):break
            try:
                intake(db,json.loads(line))
                accepted+=1
            except (ValueError,TypeError,KeyError):
                rejected+=1
            with db:
                db.execute("INSERT OR REPLACE INTO innovation_cursor VALUES(?,?)",(key,f.tell()))
    return {"accepted":accepted,"rejected":rejected}

def approve(db,key):
    """Explicit local review decision; no commercial approval."""
    init(db)
    with db:
        return db.execute("UPDATE innovation_needs SET status='design_approved' WHERE id=? AND status='fixture_passed'",(key,)).rowcount==1

def load_approved(db,programs):
    init(db)
    added=0
    for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved' ORDER BY id"):
        spec=json.loads(raw)
        compiler=COMPILERS[spec["kind"]]
        definition=compiler(spec)
        if any(existing==definition for existing in programs.values()):continue
        sku="FLUX-PY-INNOV-"+key.upper()
        if sku not in programs:
            programs[sku]=definition
            added+=1
    return added

def evaluate_pending(db,state,limit=10,priority_keys=()):
    """Technical acceptance only; evidence and business review remain independent."""
    import tempfile
    from pathlib import Path
    from build_utilities import build_one
    init(db)
    limit=min(100,max(1,limit))
    # Trusted registry IDs get technical evaluation first, not automatic approval.
    rows=[]
    for key in dict.fromkeys(priority_keys):
        row=db.execute("SELECT id,contract FROM innovation_needs WHERE status='review_required' AND id=?",(key,)).fetchone()
        if row:rows.append(row)
        if len(rows)>=limit:break
    if len(rows)<limit:
        chosen={r[0] for r in rows}
        pending=db.execute("SELECT id,contract FROM innovation_needs WHERE status='review_required' ORDER BY id LIMIT ?",(limit,)).fetchall()
        rows.extend(r for r in pending if r[0] not in chosen)
        rows=rows[:limit]
    results={"fixture_passed":0,"fixture_failed":0}
    for key,raw in rows:
        try:
            spec=json.loads(raw)
            definition=COMPILERS[spec["kind"]](spec)
            with tempfile.TemporaryDirectory(dir=state) as d:
                result=build_one(Path(d),"TEST-INNOVATION",definition)
                if result.get("tests",0)<6:raise ValueError("incomplete acceptance")
            status="fixture_passed"
        except Exception:
            status="fixture_failed"
        with db:
            db.execute("UPDATE innovation_needs SET status=? WHERE id=? AND status='review_required'",(status,key))
        results[status]+=1
    return results

def auto_review(db,curated_rules,curated_aggregates,limit=100,curated_integrity=None,curated_allocation=None,curated_workflows=None):
    """Admit fixture-tested designs matching the trusted curated registry.
    Unknown needs remain isolated, not commercially qualified.
    """
    init(db)
    trusted=set()
    for kind,registry in (("rule",curated_rules),("aggregate",curated_aggregates),("integrity",curated_integrity or {}),("allocation",curated_allocation or {}),("curated",curated_workflows or {})):
        for spec in registry.values():
            fields={k:spec[k] for k in FIELDS[kind]}
            trusted.add(json.dumps({"kind":kind,**fields},sort_keys=True,separators=(",",":")))
    with db:
        db.execute("CREATE INDEX IF NOT EXISTS innovation_status ON innovation_needs(status,id)")
        db.execute("CREATE INDEX IF NOT EXISTS innovation_contract ON innovation_needs(contract,status)")
        for raw in trusted:
            db.execute("UPDATE innovation_needs SET status='fixture_passed' WHERE status='business_review_pending' AND contract=?",(raw,))
    rows=db.execute("SELECT id,contract FROM innovation_needs WHERE status='fixture_passed' ORDER BY id LIMIT ?",(min(1000,max(1,limit)),)).fetchall()
    result={"approved":0,"business_review_pending":0}
    for key,raw in rows:
        if raw in trusted and approve(db,key):
            result["approved"]+=1
        else:
            with db:
                db.execute("UPDATE innovation_needs SET status='business_review_pending' WHERE id=? AND status='fixture_passed'",(key,))
            result["business_review_pending"]+=1
    return result

def experimental_programs(db,limit=20):
    """Technical prototypes only; never grant business or commercial approval."""
    init(db)
    db.execute("CREATE TABLE IF NOT EXISTS experimental_builds(sku TEXT PRIMARY KEY,digest TEXT NOT NULL)")
    db.commit()
    programs={}
    signatures=set()
    rows=db.execute("""SELECT id,contract FROM innovation_needs
        WHERE status IN ('fixture_passed','business_review_pending')
        AND evidence LIKE 'Local model proposal from catalogue need %'
        AND NOT EXISTS (SELECT 1 FROM experimental_builds b WHERE b.sku='FLUX-EXPERIMENT-'||upper(innovation_needs.id))
        ORDER BY id LIMIT ?""",(min(100,max(1,limit)),)).fetchall()
    for key,raw in rows:
        spec=json.loads(raw)
        definition=COMPILERS[spec["kind"]](spec)
        signature=hashlib.sha256(json.dumps(definition,sort_keys=True).encode()).hexdigest()
        if signature in signatures:continue
        signatures.add(signature)
        programs["FLUX-EXPERIMENT-"+key.upper()]=definition
    return programs
