"""Candidate queue from independently verified ESCO activity evidence.
No commercial or business approval. Shares the existing planner slot.
"""
import gzip,hashlib,json,re
from pathlib import Path
import titan_esco_evidence_registry as registry
from esco_activity_filter import eligible
SOURCE_SHA='9c721f1a79bc978f8cebd00148a8f8fd75db0e393d268b66dae8eb151f140249'
SOURCE_COUNTS={'occupations':3039,'links':126051,'unique_skills':13475}
REVISION='esco121:'+SOURCE_SHA
DETAIL_SHA='c0171923296b10636b29b713ffdd353996d175909b52f47aefeb1c0eedd70a68'
DETAIL_FILE='esco121-candidate-skill-definitions.json.gz'
SOURCE_PATH=Path(__file__).resolve().parent/'sources'/'esco121-fr-activities.jsonl.gz'
DETAIL_EXCLUDED=re.compile(r'\b(?:commander|passer une commande|envoyer|diffuser|deposer|executer|transmettre|prendre des mesures|engrenag\w*|rapport de transmission|fluides?|appareils?|dispositifs?|equipements? a manipuler|militaire|armes?|munitions?)\b')
def skill_detail(path,skill,label):
    from esco_activity_filter import EXCLUDED,plain
    f=Path(path).with_name(DETAIL_FILE)
    if not f.is_file() or f.is_symlink() or f.stat().st_size>500_000:return None
    raw=f.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=DETAIL_SHA:return None
    x=json.loads(gzip.decompress(raw))
    if x.get('schema')!=1 or x.get('provenance',{}).get('source_snapshot_sha256')!='8001611f926d38a40f3d6181ad4c0b550d08d9eea69a51e123ad5baacb358551' or len(x.get('rows',[]))!=114:return None
    row=next((r for r in x['rows'] if r.get('uri')==skill),None)
    if not row or row.get('status')!='released' or plain(row.get('label',''))!=plain(label):return None
    desc=row.get('description')
    if not isinstance(desc,str) or not desc or EXCLUDED.search(plain(desc)) or DETAIL_EXCLUDED.search(plain(desc+' '+label)):return None
    return row
def init(db):
    registry.init(db)
    db.execute('CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
    db.execute('''CREATE TABLE IF NOT EXISTS esco_activity_design(need_id TEXT PRIMARY KEY,revision TEXT NOT NULL,occupation_uri TEXT NOT NULL,skill_uri TEXT NOT NULL,relation TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('queued','attempted')),UNIQUE(revision,skill_uri))''')
def identity(occupation,skill,relation,label):
    return hashlib.sha256(json.dumps(['esco121-activity',occupation,skill,relation,label],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def verified_record(path,occupation,skill,relation):
    path=Path(path)
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=registry.MAX_FILE:return None
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(128*1024),b''):h.update(chunk)
    if h.hexdigest()!=SOURCE_SHA:return None
    with gzip.open(path,'rb') as f:
        head=registry.checked_line(f)
        if not isinstance(head,dict) or head.get('counts')!=SOURCE_COUNTS:return None
        for _ in range(SOURCE_COUNTS['occupations']):
            x=registry.checked_line(f)
            if x is None:return None
            if x['uri']!=occupation:continue
            for a in x['skills']:
                if a['uri']==skill and a['relation']==relation and eligible(a,x):return x,a
            return None
    return None
def source_context(db,key,path=SOURCE_PATH):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='esco_activity_design'").fetchone():return None
    r=db.execute('''SELECT d.revision,d.occupation_uri,d.skill_uri,d.relation,o.label,o.description,a.label,a.skill_type,n.occupation,n.title,n.benefit,n.source_revision
      FROM esco_activity_design d JOIN esco_occupations o ON o.revision=d.revision AND o.uri=d.occupation_uri
      JOIN esco_skills a ON a.revision=d.revision AND a.occupation_uri=d.occupation_uri AND a.skill_uri=d.skill_uri AND a.relation=d.relation
      JOIN discovery_needs n ON n.id=d.need_id WHERE d.need_id=? AND a.eligible=1''',(key,)).fetchone()
    if not r:return None
    rev,occ,skill,relation,occ_label,description,label,skill_type,stored_occ,title,benefit,source_revision=r
    if rev!=SOURCE_SHA or key!=identity(occ,skill,relation,label) or (stored_occ,title,source_revision)!=(occ,label,REVISION):return None
    actual=verified_record(path,occ,skill,relation)
    if actual is None:return None
    o,a=actual
    if (o['label'],o['description'],a['label'],a['type'])!=(occ_label,description,label,skill_type):return None
    detail=skill_detail(path,skill,label)
    if detail is None or benefit!=detail['description']:return None
    return {'title':occ_label,'activities':description,'activity_evidence':{'source':'European Commission ESCO v1.2.1','occupation_uri':occ,'skill_uri':skill,'relationship':relation,'label':label,'definition':detail['description'],'definition_source_sha256':DETAIL_SHA,'skill_type':skill_type,'market_demand_verified':False}}
def admit_next(db,path):
    init(db)
    if db.execute("SELECT 1 FROM esco_activity_design WHERE status='queued' LIMIT 1").fetchone():return None
    definitions=[]
    for (skill,label) in db.execute('SELECT DISTINCT skill_uri,label FROM esco_skills WHERE revision=? AND eligible=1',(SOURCE_SHA,)):
        if skill_detail(path,skill,label) is not None:definitions.append(skill)
    if not definitions:return None
    params=','.join('?' for _ in definitions)
    row=db.execute('''WITH skill_frequency AS (SELECT skill_uri,count(*) AS frequency FROM esco_skills WHERE revision=? AND eligible=1 GROUP BY skill_uri), effort AS (SELECT occupation_uri,count(*) AS attempts FROM esco_activity_design WHERE revision=? GROUP BY occupation_uri)
      SELECT a.occupation_uri,a.skill_uri,a.relation,a.label FROM esco_skills a
      JOIN skill_frequency f ON f.skill_uri=a.skill_uri LEFT JOIN effort e ON e.occupation_uri=a.occupation_uri
      WHERE a.revision=? AND a.eligible=1 AND a.skill_uri IN ('''+params+''') AND NOT EXISTS(SELECT 1 FROM esco_activity_design d WHERE d.revision=a.revision AND d.skill_uri=a.skill_uri)
      ORDER BY COALESCE(e.attempts,0),CASE WHEN a.relation='hasEssentialSkill' THEN 0 ELSE 1 END,f.frequency,a.skill_uri,a.occupation_uri LIMIT 1''',(SOURCE_SHA,SOURCE_SHA,SOURCE_SHA,*definitions)).fetchone()
    if row is None:return None
    occ,skill,relation,label=row;proof=verified_record(path,occ,skill,relation)
    if proof is None or proof[1]['label']!=label:return None
    key=identity(occ,skill,relation,label)
    detail=skill_detail(path,skill,label)
    if detail is None:return None
    benefit=detail['description']
    # Exact official label and definition, not an invented specification.
    with db:
        existing=db.execute('SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone()
        if existing is not None and existing!=(occ,label,benefit,REVISION):return None
        db.execute('INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)',(key,occ,label,benefit,REVISION))
        db.execute("INSERT OR IGNORE INTO esco_activity_design VALUES(?,?,?,?,?,'queued')",(key,SOURCE_SHA,occ,skill,relation))
        if source_context(db,key,path) is None:raise ValueError('source context validation failed')
    return key
def queued_candidate(db,path):
    init(db)
    row=db.execute("SELECT need_id FROM esco_activity_design WHERE status='queued' LIMIT 1").fetchone()
    key=row[0] if row else admit_next(db,path)
    if key is None or source_context(db,key,path) is None:return None
    n=db.execute('SELECT title,benefit,occupation FROM discovery_needs WHERE id=?',(key,)).fetchone()
    return (key,n[0],n[1],'esco_official',n[2])
def mark_attempt(db,key):
    init(db)
    with db:db.execute("UPDATE esco_activity_design SET status='attempted' WHERE need_id=? AND status='queued'",(key,))


def is_official(db,key):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='esco_activity_design'").fetchone() and db.execute('SELECT 1 FROM esco_activity_design WHERE need_id=?',(key,)).fetchone():return True
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='discovery_needs'").fetchone() and 'source_revision' in {x[1] for x in db.execute('PRAGMA table_info(discovery_needs)')}:
        row=db.execute('SELECT source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone()
        return bool(row and isinstance(row[0],str) and row[0].startswith('esco121:'))
    return False
