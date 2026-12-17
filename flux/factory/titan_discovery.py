"""Discover catalogue-derived needs, not proof of market demand."""
import hashlib,json,sqlite3
from pathlib import Path

def discover(db,root,limit=250):
    source=Path(root)/"flux/metiers/systems.json"
    if not source.is_file():return {"source_missing":True}
    raw=source.read_bytes()
    revision=hashlib.sha256(raw).hexdigest()
    data=json.loads(raw)
    db.execute("CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY, occupation TEXT, title TEXT, benefit TEXT, source_revision TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS discovery_progress(revision TEXT PRIMARY KEY, position INTEGER)")
    row=db.execute("SELECT position FROM discovery_progress WHERE revision=?",(revision,)).fetchone()
    start=row[0] if row else 0
    entries=[(job,item) for job,items in sorted(data.items()) for item in items]
    added=0
    with db:
        for job,item in entries[start:start+limit]:
            title=item.get("title","").strip()
            benefit=item.get("benefit","").strip()
            if not title or not benefit:continue
            key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
            added+=db.execute("INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)",(key,job,title,benefit,revision)).rowcount
        end=min(len(entries),start+limit)
        db.execute("INSERT OR REPLACE INTO discovery_progress VALUES(?,?)",(revision,end))
    return {"source_descriptions":len(entries),"processed":end,"new_candidates":added,"complete":end==len(entries),"market_demand_verified":False}

def classify(db,limit=250):
    """Route descriptions to design families; do not infer missing data contracts."""
    import re,unicodedata
    db.execute("CREATE TABLE IF NOT EXISTS discovery_triage(id TEXT PRIMARY KEY, family TEXT NOT NULL, state TEXT NOT NULL)")
    rows=db.execute("""SELECT n.id,n.title,n.benefit FROM discovery_needs n
        LEFT JOIN discovery_triage t ON t.id=n.id WHERE t.id IS NULL
        ORDER BY n.id LIMIT ?""",(min(1000,max(1,limit)),)).fetchall()
    counts={}
    with db:
        for key,title,benefit in rows:
            text=unicodedata.normalize("NFKD",title+" "+benefit).encode("ascii","ignore").decode().lower()
            if re.search(r"\b(doublon|duplicat)\w*",text):family="deduplication"
            elif re.search(r"\b(completude|manquant|renseigne)\w*",text):family="completeness"
            elif re.search(r"\b(retard|echeance|expiration)\w*",text):family="deadline"
            elif re.search(r"\b(comparer|seuil|cible|ecart)\w*",text):family="comparison"
            else:family="unclassified"
            db.execute("INSERT OR IGNORE INTO discovery_triage VALUES(?,?,?)",(key,family,"schema_required"))
            counts[family]=counts.get(family,0)+1
    return counts

def design_backlog(db,limit=20):
    """Rank unresolved functional families by catalogue coverage, not market demand."""
    rows=db.execute("""SELECT t.family,count(*),count(DISTINCT n.occupation)
        FROM discovery_triage t JOIN discovery_needs n ON n.id=t.id
        WHERE t.state='schema_required'
        GROUP BY t.family ORDER BY count(DISTINCT n.occupation) DESC,t.family LIMIT ?""",
        (min(100,max(1,limit)),)).fetchall()
    return [{"family":family,"descriptions":count,"occupations":jobs,
             "market_demand_verified":False} for family,count,jobs in rows]
