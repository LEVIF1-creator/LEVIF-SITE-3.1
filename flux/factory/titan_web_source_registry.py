"""Separate web economic context source. No software or site admission."""
import gzip,hashlib,json,re,sqlite3
from pathlib import Path
SOURCE_SHA='0d5e8961d8698f56d66c8ea4fb8b5caf181aa084061132afaa6b1a8abd8202b7'
RAW_SHA='5853ec6849edcc9db1059f9695145fc993cd3c9e407ebd77e33a6aefa03b64ae'
COUNTS={1:22,2:87,3:284,4:644,5:1433,6:3354}
TOTAL=sum(COUNTS.values());BATCH=32;MAX_LINE=10000
CODE=re.compile(r'^(?:[A-V]|[0-9]{2}(?:\.[0-9]{1,2}(?:\.[0-9]{1,2})?)?)$')
def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS web_cpa_context(source_revision TEXT NOT NULL,code TEXT NOT NULL,label TEXT NOT NULL,parent TEXT,level INTEGER NOT NULL,section TEXT NOT NULL,source_literal TEXT NOT NULL,status TEXT NOT NULL CHECK(status='context_only'),PRIMARY KEY(source_revision,code))''')
    db.execute('''CREATE TABLE IF NOT EXISTS web_cpa_cursor(source_revision TEXT PRIMARY KEY,position INTEGER NOT NULL,complete INTEGER NOT NULL CHECK(complete IN (0,1)))''')
def verify_row(r):
    if not isinstance(r,dict) or set(r)!={'code','source_code_literal','label','parent','level','section','source_scope','market_demand_verified'}:raise ValueError('bad source schema')
    c=r['code'];label=r['label'];level=r['level'];section=r['section']
    if not isinstance(c,str) or not CODE.fullmatch(c) or type(level) is not int or level!=len(c.replace('.','')) or level not in COUNTS:raise ValueError('bad classification code')
    if not isinstance(label,str) or not label or len(label)>1200 or label!=' '.join(label.split()) or any(ord(x)<32 for x in label):raise ValueError('bad source description')
    if not isinstance(section,str) or not re.fullmatch('[A-V]',section):raise ValueError('bad section')
    if r['source_code_literal']!=c and (r['source_code_literal'],c)!=('15.12.','15.12'):raise ValueError('unexpected code change')
    if r['source_scope']!='economic_product_or_service' or r['market_demand_verified'] is not False:raise ValueError('bad evidence scope')
    if level==1:parent=None
    elif level==2:parent=section
    elif level==3:parent=c[:2]
    elif level in (4,6):parent=c[:-1]
    else:parent=c.rsplit('.',1)[0]
    if r['parent']!=parent or (level==1 and section!=c):raise ValueError('bad parent')
def line(f):
    b=f.readline(MAX_LINE+1)
    if not b:return None
    if len(b)>MAX_LINE or not b.endswith(b'\n'):raise ValueError('bad stream line')
    return json.loads(b)
def metrics(db):
    init(db);cursor=db.execute('SELECT position,complete FROM web_cpa_cursor WHERE source_revision=?',(SOURCE_SHA,)).fetchone() or (0,0)
    counts=dict(db.execute('SELECT level,count(*) FROM web_cpa_context WHERE source_revision=? GROUP BY level',(SOURCE_SHA,)))
    return {'processed':cursor[0],'complete':bool(cursor[1]),'economic_context_rows':sum(counts.values()),'terminal_economic_contexts':counts.get(6,0),'admitted_site_requirements_from_source':0,'manufactured_sites_from_source':0,'market_demand_verified':False}
def sync(db,path,limit=BATCH):
    path=Path(path)
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=500_000:raise ValueError('source unavailable')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=SOURCE_SHA:raise ValueError('source integrity mismatch')
    init(db)
    pos,complete=db.execute('SELECT position,complete FROM web_cpa_cursor WHERE source_revision=?',(SOURCE_SHA,)).fetchone() or (0,0)
    if complete:return metrics(db)
    if not 0<=pos<=TOTAL:raise ValueError('bad cursor')
    if type(limit) is not int or limit<=0:raise ValueError('bad budget')
    limit=min(limit,BATCH)
    with gzip.open(path,'rb') as f:
        h=line(f)
        if not isinstance(h,dict) or h.get('schema')!=1 or h.get('records')!=TOTAL or h.get('level_counts')!={str(k):v for k,v in COUNTS.items()} or h.get('provenance',{}).get('source_sha256')!=RAW_SHA:raise ValueError('source header')
        for _ in range(pos):
            if line(f) is None:raise ValueError('truncated source')
        with db:
            for _ in range(min(limit,TOTAL-pos)):
                r=line(f)
                if r is None:raise ValueError('truncated source')
                verify_row(r)
                if r['parent'] is not None:
                    q=db.execute('SELECT section,level FROM web_cpa_context WHERE source_revision=? AND code=?',(SOURCE_SHA,r['parent'])).fetchone()
                    if q!=(r['section'],r['level']-1):raise ValueError('missing or inconsistent parent')
                db.execute('INSERT INTO web_cpa_context VALUES(?,?,?,?,?,?,?,\'context_only\')',(SOURCE_SHA,r['code'],r['label'],r['parent'],r['level'],r['section'],r['source_code_literal']))
                pos+=1
            done=pos==TOTAL
            if done:
                if line(f) is not None:raise ValueError('extra source rows')
                if dict(db.execute('SELECT level,count(*) FROM web_cpa_context WHERE source_revision=? GROUP BY level',(SOURCE_SHA,)))!=COUNTS:raise ValueError('bad source coverage')
            db.execute('INSERT OR REPLACE INTO web_cpa_cursor VALUES(?,?,?)',(SOURCE_SHA,pos,int(done)))
    return metrics(db)
