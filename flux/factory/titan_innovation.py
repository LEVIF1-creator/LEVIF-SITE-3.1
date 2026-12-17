"""Private business-needs intake. Ideas never count as manufactured products."""
import hashlib,json,re
from titan_intelligence import compile_rule,compile_aggregate

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS innovation_needs(
    id TEXT PRIMARY KEY, contract TEXT NOT NULL, evidence TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'review_required')""")
    db.commit()

def intake(db,need):
    init(db)
    kind=need["kind"]
    if kind not in ("rule","aggregate"):raise ValueError("unsupported design family")
    evidence=need["evidence"]
    if not isinstance(evidence,str) or not evidence.strip() or len(evidence)>500:raise ValueError("evidence required")
    fields={k:need[k] for k in ("identifier","actual","threshold")}
    if kind=="rule":fields["operator"]=need["operator"]
    compiler=compile_rule if kind=="rule" else compile_aggregate
    compiler(fields)
    canonical=json.dumps({"kind":kind,**fields},sort_keys=True,separators=(",",":"))
    key=hashlib.sha256(canonical.encode()).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO innovation_needs(id,contract,evidence) VALUES(?,?,?)",(key,canonical,evidence))
    return key

def metrics(db):
    init(db)
    return {"needs":dict(db.execute("SELECT status,count(*) FROM innovation_needs GROUP BY status")),"manufactured_products":0}
