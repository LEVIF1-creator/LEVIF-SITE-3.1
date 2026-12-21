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
    import titan_innovation
    titan_innovation.init(db)
    rows=db.execute("""SELECT t.family,count(*),count(DISTINCT n.occupation)
        FROM discovery_triage t JOIN discovery_needs n ON n.id=t.id
        WHERE t.state='schema_required'
        AND NOT EXISTS (SELECT 1 FROM discovery_contract_links l JOIN innovation_needs i ON i.id=l.contract_id
            WHERE l.need_id=n.id AND i.status='design_approved')
        GROUP BY t.family ORDER BY count(DISTINCT n.occupation) DESC,t.family LIMIT ?""",
        (min(100,max(1,limit)),)).fetchall()
    return [{"family":family,"descriptions":count,"occupations":jobs,
             "market_demand_verified":False} for family,count,jobs in rows]

# Conservative, versioned routing. A route is coverage, not another product or
# proof that a fictional catalogue description corresponds to market demand.
ROUTER_REVISION=1
def route_title(title,benefit):
    import re,unicodedata
    norm=lambda text:unicodedata.normalize("NFKD",text).encode("ascii","ignore").decode().lower()
    t,b=norm(title),norm(benefit)
    s=t+" "+b
    if re.search(r"\b(contradict\w*|contradiction\w*)\b",s) and re.search(r"\b(mention\w*|declar\w*|reference\w*)\b",s):
        return "DECLARED-REFERENCE-CONFLICT"
    if re.search(r"\b(revision\w*|version\w*|indice\w*)\b",s) and re.search(r"\b(comparer|differ\w*|diverg\w*|ancien\w*|autre)\b",s):
        return "REGISTER-VERSION-CHECK"
    if "tolerance" in s and re.search(r"\b(montant\w*|budget\w*|centime\w*)\b",s):
        return "AMOUNT-TOLERANCE-RECONCILIATION"
    if re.search(r"\b(echeance\w*|jalon\w*|date\w*)\b",s) and re.search(r"\b(revue\w*|relecture\w*)\b",s) and re.search(r"\b(depass\w*|echu\w*|retard\w*|au-dela)\b",s):
        return "OPEN-REVIEW-DEADLINE"
    if re.search(r"\b(clos\w*|ferm\w*|transfer\w*|pret\w*)\b",s) and re.search(r"\b(sans|absence|manqu\w*)\b",s) and re.search(r"\b(trace\w*|preuve\w*|reference\w*|recapitulatif\w*|bordereau\w*)\b",s):
        return "CONDITIONAL-TRACE-CHECK"
    # Counts of register rows are not evidence of identifier-level membership.
    if re.search(r"\b(registre\w*|inventaire\w*)\b",s) and re.search(r"\b(identifiant\w*|reference\w*)\b",s) and re.search(r"\b(absent\w*|manquant\w*)\b",s) and "nombre" not in b:
        return "REGISTER-MEMBERSHIP-RECONCILIATION"
    return None

def route_contracts(db,limit=500):
    import titan_innovation
    titan_innovation.init(db)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone():
        return {"processed":0,"linked":0,"new_contracts":0,"source_missing":True}
    db.execute("""CREATE TABLE IF NOT EXISTS discovery_routes(
        need_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, workflow TEXT)""")
    db.commit()
    rows=db.execute("""SELECT n.id,n.title,n.benefit FROM discovery_needs n
        LEFT JOIN discovery_routes r ON r.need_id=n.id
        WHERE r.need_id IS NULL OR r.revision<?
        ORDER BY n.id LIMIT ?""",(ROUTER_REVISION,min(2000,max(1,limit)))).fetchall()
    result={"processed":len(rows),"linked":0,"new_contracts":0}
    keys={}
    for key,title,benefit in rows:
        workflow=route_title(title,benefit)
        if workflow and workflow not in keys:
            before=db.total_changes
            keys[workflow]=titan_innovation.intake(db,{"kind":"curated","workflow":workflow,"evidence":"Deterministic catalogue route: "+workflow})
            result["new_contracts"]+=int(db.total_changes>before)
        with db:
            if workflow:
                result["linked"]+=db.execute("INSERT OR IGNORE INTO discovery_contract_links VALUES(?,?)",(key,keys[workflow])).rowcount
            db.execute("INSERT OR REPLACE INTO discovery_routes VALUES(?,?,?)",(key,ROUTER_REVISION,workflow))
    result["remaining"]=db.execute("""SELECT count(*) FROM discovery_needs n
        LEFT JOIN discovery_routes r ON r.need_id=n.id WHERE r.need_id IS NULL OR r.revision<?""",(ROUTER_REVISION,)).fetchone()[0]
    result["covered_needs"]=db.execute("SELECT count(DISTINCT need_id) FROM discovery_contract_links").fetchone()[0]
    return result


def design_coverage(db):
    """Disjoint coverage counts; a linked proposal is not a fabricated product."""
    import titan_innovation
    titan_innovation.init(db)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone():return {"source_missing":True}
    rows=db.execute("""SELECT state,count(*) FROM (
        SELECT CASE
          WHEN MAX(CASE WHEN i.status='design_approved' THEN 1 ELSE 0 END)=1 THEN 'technically_covered'
          WHEN MAX(CASE WHEN i.status IN ('review_required','fixture_passed') THEN 1 ELSE 0 END)=1 THEN 'evaluation_pending'
          WHEN MAX(CASE WHEN i.status='business_review_pending' THEN 1 ELSE 0 END)=1 THEN 'prototype_review'
          WHEN MAX(CASE WHEN i.status='fixture_failed' THEN 1 ELSE 0 END)=1 THEN 'failed_only'
          ELSE 'no_linked_contract' END AS state
        FROM discovery_needs n LEFT JOIN discovery_contract_links l ON l.need_id=n.id
        LEFT JOIN innovation_needs i ON i.id=l.contract_id GROUP BY n.id)
        GROUP BY state""").fetchall()
    counts={k:0 for k in ("technically_covered","evaluation_pending","prototype_review","failed_only","no_linked_contract")}
    counts.update(dict(rows))
    return {"indexed_needs":sum(counts.values()),"counts":counts,"unresolved_needs":sum(counts.values())-counts["technically_covered"],
            "market_demand_verified":False}
