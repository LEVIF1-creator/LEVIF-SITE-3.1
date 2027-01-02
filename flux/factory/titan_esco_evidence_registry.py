"""Bounded ESCO evidence importer; separate URI scope and no need/product admission.
Must be called with a trusted, complete release snapshot digest and counts.
No external fetch, no writes beyond caller-owned database, no job conflation.
"""
import gzip,hashlib,json,re
from pathlib import Path
from esco_activity_filter import eligible
BATCH=32;MAX_LINE=2_000_000;MAX_FILE=32*1024*1024
OCC=re.compile(r'http://data\.europa\.eu/esco/occupation/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
SKILL=re.compile(r'http://data\.europa\.eu/esco/skill/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
SHA=re.compile(r'[0-9a-f]{64}')
def text(v,n,empty=False):
    if not isinstance(v,str) or len(v)>n or not empty and not v or v!=' '.join(v.split()) or any(ord(x)<32 for x in v):raise ValueError('bad source text')
def init(db):
    db.execute('CREATE TABLE IF NOT EXISTS esco_occupations(revision TEXT NOT NULL,uri TEXT NOT NULL,label TEXT NOT NULL,description TEXT NOT NULL,PRIMARY KEY(revision,uri))')
    db.execute('CREATE TABLE IF NOT EXISTS esco_skills(revision TEXT NOT NULL,occupation_uri TEXT NOT NULL,skill_uri TEXT NOT NULL,label TEXT NOT NULL,skill_type TEXT,relation TEXT NOT NULL,eligible INTEGER NOT NULL,PRIMARY KEY(revision,occupation_uri,skill_uri,relation))')
    db.execute('CREATE INDEX IF NOT EXISTS esco_skill_candidates ON esco_skills(revision,eligible,skill_uri,occupation_uri)')
    db.execute('CREATE TABLE IF NOT EXISTS esco_cursor(revision TEXT PRIMARY KEY,position INTEGER NOT NULL,complete INTEGER NOT NULL CHECK(complete IN (0,1)))')
def metrics(db,revision):
    init(db);pos,complete=db.execute('SELECT position,complete FROM esco_cursor WHERE revision=?',(revision,)).fetchone() or (0,0)
    return {'processed':pos,'complete':bool(complete),'source_occupations':db.execute('SELECT count(*) FROM esco_occupations WHERE revision=?',(revision,)).fetchone()[0],'activity_links':db.execute('SELECT count(*) FROM esco_skills WHERE revision=?',(revision,)).fetchone()[0],'unique_skill_uris':db.execute('SELECT count(DISTINCT skill_uri) FROM esco_skills WHERE revision=?',(revision,)).fetchone()[0],'candidate_skill_uris':db.execute('SELECT count(DISTINCT skill_uri) FROM esco_skills WHERE revision=? AND eligible=1',(revision,)).fetchone()[0],'designs_admitted':0,'products_manufactured':0,'counts_scope':'registry_import_only','market_demand_verified':False}
def checked_line(f):
    b=f.readline(MAX_LINE+1)
    if not b:return None
    if len(b)>MAX_LINE or not b.endswith(b'\n'):raise ValueError('bad source line')
    return json.loads(b)
def verify(r):
    if not isinstance(r,dict) or set(r)!={'uri','label','description','skills'} or not isinstance(r['uri'],str) or not OCC.fullmatch(r['uri']):raise ValueError('invalid occupation')
    text(r['label'],500);text(r['description'],16000,True)
    if not isinstance(r['skills'],list) or len(r['skills'])>1000:raise ValueError('skill bound')
    seen=set()
    for a in r['skills']:
        if not isinstance(a,dict) or set(a)!={'uri','label','type','relation'} or not isinstance(a['uri'],str) or not SKILL.fullmatch(a['uri']) or a['relation'] not in ('hasEssentialSkill','hasOptionalSkill') or (a['uri'],a['relation']) in seen:raise ValueError('invalid or duplicate skill')
        seen.add((a['uri'],a['relation']));text(a['label'],1000)
        if a['type'] not in (None,'http://data.europa.eu/esco/skill-type/skill','http://data.europa.eu/esco/skill-type/knowledge'):raise ValueError('unknown skill type')
def sync(db,path,expected_sha,expected_counts,limit=BATCH):
    path=Path(path)
    if not isinstance(expected_sha,str) or not SHA.fullmatch(expected_sha):raise ValueError('trusted digest required')
    if not isinstance(expected_counts,dict) or set(expected_counts)!={'occupations','links','unique_skills'} or any(type(v) is not int or v<1 for v in expected_counts.values()) or expected_counts['occupations']>3658 or expected_counts['links']>400000 or expected_counts['unique_skills']>20000:raise ValueError('trusted counts required')
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=MAX_FILE:raise ValueError('source unavailable')
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(128*1024),b''):h.update(chunk)
    if h.hexdigest()!=expected_sha:raise ValueError('source changed')
    init(db);pos,complete=db.execute('SELECT position,complete FROM esco_cursor WHERE revision=?',(expected_sha,)).fetchone() or (0,0)
    if complete:return metrics(db,expected_sha)
    if not 0<=pos<=expected_counts['occupations'] or type(limit) is not int or limit<=0:raise ValueError('bad cursor or budget')
    with gzip.open(path,'rb') as f:
        header=checked_line(f);p=header.get('provenance',{}) if isinstance(header,dict) else {}
        if header.get('schema')!=1 or header.get('counts')!=expected_counts or p.get('version')!='v1.2.1' or p.get('language')!='fr' or p.get('api_total')!=3658 or len(p.get('page_receipts',[]))!=37 or p.get('source_api')!='https://ec.europa.eu/esco/api/resource/occupation':raise ValueError('incorrect or incomplete source header')
        for _ in range(pos):
            if checked_line(f) is None:raise ValueError('truncated source')
        with db:
            for _ in range(min(BATCH,limit,expected_counts['occupations']-pos)):
                r=checked_line(f)
                if r is None:raise ValueError('truncated source')
                verify(r);db.execute('INSERT INTO esco_occupations VALUES(?,?,?,?)',(expected_sha,r['uri'],r['label'],r['description']))
                for a in r['skills']:
                    db.execute('INSERT INTO esco_skills VALUES(?,?,?,?,?,?,?)',(expected_sha,r['uri'],a['uri'],a['label'],a['type'],a['relation'],int(eligible(a,r))))
                pos+=1
            done=pos==expected_counts['occupations']
            if done:
                if checked_line(f) is not None:raise ValueError('extra source records')
                m=metrics(db,expected_sha)
                if (m['source_occupations'],m['activity_links'],m['unique_skill_uris'])!=(expected_counts['occupations'],expected_counts['links'],expected_counts['unique_skills']):raise ValueError('coverage mismatch')
            db.execute('INSERT OR REPLACE INTO esco_cursor VALUES(?,?,?)',(expected_sha,pos,int(done)))
    return metrics(db,expected_sha)
