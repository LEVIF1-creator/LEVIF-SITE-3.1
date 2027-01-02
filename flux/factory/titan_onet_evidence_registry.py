"""Bounded local O*NET evidence registry; no admission, no products, no crosswalk inference."""
import gzip,hashlib,json,re,sqlite3
from pathlib import Path
import onet_activity_filter as source
ROOT=Path(__file__).resolve().parent/'sources'
EVIDENCE=ROOT/'onet31.1-en-occupation-task-evidence.jsonl.gz'
ALIASES=ROOT/'onet31.1-en-alias-links.jsonl.gz'
COUNTS={"counts": {"occupation_codes": 1016, "data_level_occupations": 923, "tasks_total": 18838, "alias_links": 54295, "unique_job_title_labels_casefolded": 44803, "candidate_tasks_for_study": 90, "occupations_with_candidate": 53, "task_types": {"Core": 14071, "Supplemental": 4349, "unspecified": 418}}, "source_sha256": "83d71bd979f4921b0666ad5b2d0b0304391d21d7111d30035014cec362f03734", "aliases_sha256": "72e6ea884919f2b08fcb164406c45b1d7771191e33fe0b70fa17d284b0805c51"}
MAX_LINE=2_000_000;BATCH=32

def init(db):
 db.executescript('''CREATE TABLE IF NOT EXISTS onet_jobs(code TEXT PRIMARY KEY,title TEXT NOT NULL,data_level INTEGER NOT NULL,task_count INTEGER NOT NULL,alias_count INTEGER NOT NULL,context TEXT);
 CREATE TABLE IF NOT EXISTS onet_safe_tasks(task_id TEXT PRIMARY KEY,code TEXT NOT NULL,text TEXT NOT NULL,task_type TEXT NOT NULL,date TEXT,domain_source TEXT,admission TEXT NOT NULL CHECK(admission='study_only'));
 CREATE TABLE IF NOT EXISTS onet_aliases(code TEXT NOT NULL,title TEXT NOT NULL,short_title TEXT,sources TEXT,PRIMARY KEY(code,title));
 CREATE TABLE IF NOT EXISTS onet_cursors(source TEXT PRIMARY KEY,position INTEGER NOT NULL,complete INTEGER NOT NULL);''')
def line(f):
 b=f.readline(MAX_LINE+1)
 if not b:return None
 if len(b)>MAX_LINE or not b.endswith(b'\n'):raise ValueError('bad source stream')
 return json.loads(b)
def checked(path,digest):
 if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('source changed')
def sync(db,which='occupations',limit=BATCH,source_dir=ROOT):
 if which not in ('occupations','aliases') or type(limit) is not int or limit<=0:raise ValueError('bounded source options')
 path,digest=(EVIDENCE,COUNTS['source_sha256']) if which=='occupations' else (ALIASES,COUNTS['aliases_sha256']);path=Path(source_dir)/path.name;checked(path,digest);init(db)
 pos,done=db.execute('SELECT position,complete FROM onet_cursors WHERE source=?',(which,)).fetchone() or (0,0)
 if done:return metrics(db)
 if which=='aliases' and db.execute('SELECT count(*) FROM onet_jobs').fetchone()[0]!=1016:return {'status':'occupations_import_first'}
 with gzip.open(path,'rb') as f:
  if which=='occupations':
   h=line(f)
   if h.get('schema')!=1 or h.get('counts')!=COUNTS['counts'] or h.get('provenance',{}).get('release')!='31.1':raise ValueError('source header')
  for _ in range(pos):
   if line(f) is None:raise ValueError('truncated source')
  with db:
   for _ in range(min(BATCH,limit)):
    x=line(f)
    if x is None:done=1;break
    code=x['code']
    if not source.CODE.fullmatch(code):raise ValueError('bad code')
    if which=='occupations':
     if set(x)!={'code','title','data_level','task_count','alias_links','candidate_context','candidate_tasks'} or type(x['data_level']) is not bool or not isinstance(x['title'],str) or type(x['task_count']) is not int or type(x['alias_links']) is not int or x['task_count']<0 or x['alias_links']<0 or len(x['candidate_tasks'])>x['task_count']:raise ValueError('bad job')
     if bool(x['task_count'])!=x['data_level'] or bool(x['candidate_context'])!=bool(x['candidate_tasks']):raise ValueError('scope mismatch')
     db.execute('INSERT INTO onet_jobs VALUES(?,?,?,?,?,?)',(code,x['title'],int(x['data_level']),x['task_count'],x['alias_links'],x['candidate_context']))
     for t in x['candidate_tasks']:
      if not re.fullmatch(r'\d+',t['id']) or t['type']!='Core' or not source.candidate({'Title':x['title'],'Description':x['candidate_context'],'O*NET-SOC Code':code},{'Task':t['text'],'Task Type':t['type']}):raise ValueError('task scope mismatch')
      db.execute("INSERT INTO onet_safe_tasks VALUES(?,?,?,?,?,?,'study_only')",(t['id'],code,t['text'],t['type'],t['date'],t['domain_source']))
    else:
     count=db.execute('SELECT alias_count FROM onet_jobs WHERE code=?',(code,)).fetchone()
     if count!=(len(x['aliases']),) or len(x['aliases'])>3000:raise ValueError('alias link mismatch')
     for a in x['aliases']:db.execute('INSERT INTO onet_aliases VALUES(?,?,?,?)',(code,a['title'],a['short_title'],a['sources']))
    pos+=1
   if done:
    m=metrics(db);c=COUNTS['counts']
    if which=='occupations' and (m['occupation_codes'],m['data_level_occupations'],m['tasks_total'],m['candidate_tasks_for_study'])!=(c['occupation_codes'],c['data_level_occupations'],c['tasks_total'],c['candidate_tasks_for_study']):raise ValueError('occupation coverage')
    if which=='aliases' and m['alias_links']!=c['alias_links']:raise ValueError('alias coverage')
   db.execute('INSERT OR REPLACE INTO onet_cursors VALUES(?,?,?)',(which,pos,int(done)))
 return metrics(db)
def metrics(db):
 row=db.execute('SELECT count(*),coalesce(sum(data_level),0),coalesce(sum(task_count),0) FROM onet_jobs').fetchone();return {'occupation_codes':row[0],'data_level_occupations':row[1],'tasks_total':row[2],'candidate_tasks_for_study':db.execute('SELECT count(*) FROM onet_safe_tasks').fetchone()[0],'alias_links':db.execute('SELECT count(*) FROM onet_aliases').fetchone()[0],'cursor':dict((a,[b,bool(c)]) for a,b,c in db.execute('SELECT * FROM onet_cursors')),'needs_admitted':0,'products_manufactured':0,'market_demand_verified':False}


def sync_next(db,root,limit=BATCH):
    """Share one profile budget; aliases are context and start after occupation import."""
    init(db)
    occupation=db.execute("SELECT position,complete FROM onet_cursors WHERE source='occupations'").fetchone() or (0,0)
    kind='aliases' if occupation[1] else 'occupations'
    old=db.execute('SELECT position,complete FROM onet_cursors WHERE source=?',(kind,)).fetchone() or (0,0)
    result=sync(db,kind,limit,Path(root)/'flux/factory/sources')
    new=result['cursor'].get(kind,[0,False])
    return {**result,'source_kind':kind,'processed':new[0],'new_profiles':new[0]-old[0],'complete':bool(result['cursor'].get('aliases',[0,False])[1])}
