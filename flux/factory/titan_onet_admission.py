"""One official O*NET study request; exact English source, no identity conflation.
The ordinary planner/reviewer remains mandatory. Job titles and crosswalks are
not equivalent occupation identities and never create products by themselves.
"""
import gzip,hashlib,json
import titan_onet_evidence_registry as registry
import onet_activity_filter as scope
SOURCE_SHA=registry.COUNTS['source_sha256'];REVISION='onet31.1:'+SOURCE_SHA
SOURCE_PATH=registry.EVIDENCE
PREFIX='onet-soc2019:'

def exists(db,table):return bool(db.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone())
def init(db):
    db.execute('CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
    db.execute("""CREATE TABLE IF NOT EXISTS onet_activity_design(need_id TEXT PRIMARY KEY,revision TEXT NOT NULL,code TEXT NOT NULL,task_id TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('queued','attempted')),UNIQUE(revision,task_id))""")
def identity(code,task,text):return hashlib.sha256(json.dumps(['onet31.1-task',code,task,text],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def verified_record(path,code,task_id):
    registry.checked(path,SOURCE_SHA)
    with gzip.open(path,'rb') as f:
        h=registry.line(f)
        if not isinstance(h,dict) or h.get('schema')!=1 or h.get('counts')!=registry.COUNTS['counts']:return None
        for _ in range(registry.COUNTS['counts']['occupation_codes']):
            x=registry.line(f)
            if x is None:return None
            if x['code']!=code:continue
            for a in x['candidate_tasks']:
                if a['id']==task_id and a['type']=='Core' and scope.candidate({'Title':x['title'],'Description':x['candidate_context'],'O*NET-SOC Code':code},{'Task':a['text'],'Task Type':a['type']}):return x,a
            return None
    return None

def source_context(db,key,path=None):
    if not exists(db,'onet_activity_design'):return None
    r=db.execute('''SELECT d.revision,d.code,d.task_id,o.title,o.context,t.text,t.task_type,t.date,t.domain_source,n.occupation,n.title,n.benefit,n.source_revision
      FROM onet_activity_design d JOIN onet_jobs o ON o.code=d.code
      JOIN onet_safe_tasks t ON t.task_id=d.task_id AND t.code=d.code
      JOIN discovery_needs n ON n.id=d.need_id WHERE d.need_id=? AND t.admission='study_only' ''',(key,)).fetchone()
    if not r:return None
    rev,code,task,job,context,statement,typ,date,domain,occupation,title,benefit,source_revision=r
    if rev!=SOURCE_SHA or key!=identity(code,task,statement) or (occupation,title,benefit,source_revision)!=(PREFIX+code,statement,statement,REVISION):return None
    proof=verified_record(path or SOURCE_PATH,code,task)
    if proof is None:return None
    o,a=proof
    if (o['title'],o['candidate_context'],a['text'],a['type'],a['date'],a['domain_source'])!=(job,context,statement,typ,date,domain):return None
    return {'title':job,'activities':context,'activity_evidence':{'source':'O*NET 31.1 USDOL/ETA','occupation_code':PREFIX+code,'task_id':task,'skill_code':task,'label':statement,'definition':statement,'source_sha256':SOURCE_SHA,'language':'en','market_demand_verified':False}}

def admit_next(db,path=None):
    if not exists(db,'onet_safe_tasks'):return None
    init(db)
    if db.execute("SELECT 1 FROM onet_activity_design WHERE status='queued' LIMIT 1").fetchone():return None
    row=db.execute('''WITH effort AS (SELECT code,count(*) AS attempts FROM onet_activity_design WHERE revision=? GROUP BY code)
      SELECT t.code,t.task_id,t.text FROM onet_safe_tasks t LEFT JOIN effort e ON t.code=e.code
      WHERE t.admission='study_only' AND NOT EXISTS(SELECT 1 FROM onet_activity_design d WHERE d.revision=? AND d.task_id=t.task_id)
      ORDER BY COALESCE(e.attempts,0),t.code,CAST(t.task_id AS INTEGER) LIMIT 1''',(SOURCE_SHA,SOURCE_SHA)).fetchone()
    if row is None:return None
    code,task,statement=row;proof=verified_record(path or SOURCE_PATH,code,task)
    if proof is None or proof[1]['text']!=statement:return None
    key=identity(code,task,statement)
    with db:
        existing=db.execute('SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone()
        if existing is not None and existing!=(PREFIX+code,statement,statement,REVISION):return None
        db.execute('INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)',(key,PREFIX+code,statement,statement,REVISION))
        db.execute("INSERT OR IGNORE INTO onet_activity_design VALUES(?,?,?,?,'queued')",(key,SOURCE_SHA,code,task))
        if source_context(db,key,path) is None:raise ValueError('O*NET source mismatch')
    return key

def queued_candidate(db,path=None):
    if not exists(db,'onet_safe_tasks'):return None
    init(db);row=db.execute("SELECT need_id FROM onet_activity_design WHERE status='queued' LIMIT 1").fetchone()
    key=row[0] if row else admit_next(db,path)
    if key is None or source_context(db,key,path) is None:return None
    n=db.execute('SELECT title,benefit,occupation FROM discovery_needs WHERE id=?',(key,)).fetchone()
    return (key,n[0],n[1],'onet_official',n[2])
def mark_attempt(db,key):
    if exists(db,'onet_activity_design'):
        with db:db.execute("UPDATE onet_activity_design SET status='attempted' WHERE need_id=? AND status='queued'",(key,))
def is_official(db,key):
    if exists(db,'onet_activity_design') and db.execute('SELECT 1 FROM onet_activity_design WHERE need_id=?',(key,)).fetchone():return True
    if 'source_revision' in {x[1] for x in db.execute('PRAGMA table_info(discovery_needs)')}:
        row=db.execute('SELECT source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone()
        return bool(row and isinstance(row[0],str) and row[0].startswith('onet31.1:'))
    return False
