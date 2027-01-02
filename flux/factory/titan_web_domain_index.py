"""Read-only proof and resumable private index of existing TITAN web domains.
No network, publication, commerce, manufacture or domain generation.
"""
import hashlib,json,pathlib,re,sqlite3,unicodedata
from contextlib import closing
ROOT=pathlib.Path(__file__).resolve().parents[2]
MANIFEST='web-domain-manifest-v1.json'
MANIFEST_SHA='5a72bb0fca21330e47e53bc03c531aad6c9f8c629ebebb953c18ea518b018ed3'
TAXONOMY_SHA='21d7614ea0602e944199a7bba22d82f4d0b4ebf61803786bba4033a2bf450ce3'
FLEURISTE_SHA='fa793b3bb7336655ac705f906f1e2f31e2525ab22fd82d7d17459dd686bdf7b6'
HEX=re.compile(r'[a-f0-9]{64}')
PART=re.compile(r'partitions/[a-f0-9]{2}-[a-f0-9]{16}\.json')
IDENT=re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,184}')
MAX_MANIFEST=128*1024
MAX_PART=1024*1024

def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')
def bounded(path,limit):
    path=pathlib.Path(path).absolute()
    if path.resolve()!=path or not path.is_file():raise ValueError('unsafe source path')
    with path.open('rb') as f:raw=f.read(limit+1)
    if not 0<len(raw)<=limit:raise ValueError('source bounds')
    return raw

def manifest(root=ROOT):
    source=pathlib.Path(root).resolve()/'flux/titan-next'
    raw=bounded(source/MANIFEST,MAX_MANIFEST)
    if digest(raw)!=MANIFEST_SHA:raise ValueError('unreviewed web source manifest')
    m=json.loads(raw)
    if set(m)!={'schema','legacy_manifest_sha256','taxonomy_sha256','rows','parts','fleuriste_shard'} or m['schema']!=1 or m['taxonomy_sha256']!=TAXONOMY_SHA or m['rows']!=15214:raise ValueError('manifest identity')
    old=bounded(source/'partition-manifest.json',MAX_MANIFEST)
    if digest(old)!=m['legacy_manifest_sha256']:raise ValueError('legacy manifest changed')
    if len(m['parts'])!=64 or sum(p['rows'] for p in m['parts'])!=m['rows']:raise ValueError('manifest count')
    files=set()
    for part in m['parts']:
        if set(part)!={'file','rows','sha256','bytes'} or not PART.fullmatch(part['file']) or part['file'] in files or not HEX.fullmatch(part['sha256']) or not 1<=part['rows']<=2000 or not 1<=part['bytes']<=MAX_PART:raise ValueError('partition metadata')
        files.add(part['file'])
    if m['fleuriste_shard'] not in files:raise ValueError('source shard absent')
    return source,m

def rows(source,part):
    raw=bounded(source/part['file'],MAX_PART)
    if len(raw)!=part['bytes'] or digest(raw)!=part['sha256']:raise ValueError('partition digest changed')
    result=json.loads(raw)
    if not isinstance(result,list) or len(result)!=part['rows']:raise ValueError('partition count changed')
    return result

def source_snapshot(root=ROOT):
    """Verify a reviewed source row by reading only manifest+one exact shard.
    Missing/changed proof fails closed. No monolithic taxonomy read.
    """
    try:
        source,m=manifest(root)
        part=next(p for p in m['parts'] if p['file']==m['fleuriste_shard'])
        matched=[r for r in rows(source,part) if r.get('id')=='fleuriste']
        if len(matched)!=1 or digest(canonical(matched[0]))!=FLEURISTE_SHA:return None
        return m['taxonomy_sha256']
    except (OSError,ValueError,TypeError,KeyError,StopIteration):return None

def scope(d):
    source=d.get('source')
    if source=='derived-web-use-case':return 'web_use_case'
    if source=='naf':return 'economic_activity'
    if source in ('rome','esco'):return 'occupation_reference'
    if source in (None,'catalogue historique FLUX'):return 'legacy_domain'
    raise ValueError('unreviewed source scope')

def normalized(value):
    return ' '.join(re.findall(r'[^\W_]+',''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(c)),re.UNICODE))

def ingest(root,dbpath,stop_after=None):
    """Import one trusted generation into an isolated SQLite file. Resume by shard.
    No products table and no modification to legacy site/index.
    """
    source,m=manifest(root)
    import os
    dbpath=pathlib.Path(dbpath).absolute()
    if dbpath.resolve()!=dbpath or dbpath.is_symlink() or source in dbpath.parents or pathlib.Path(root).resolve() in dbpath.parents:raise ValueError('private index must be canonical and outside repository')
    # Never adopt or write into an unrelated existing SQLite database.
    created=False
    try:
        fd=os.open(dbpath,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        os.close(fd);created=True
    except FileExistsError:pass
    if not dbpath.is_file() or dbpath.is_symlink():raise ValueError('unsafe private index path')
    with closing(sqlite3.connect(dbpath)) as db:
        if not created:
            try:prior=db.execute('select hash from snapshot').fetchall()
            except sqlite3.Error as exc:raise ValueError('unrecognized existing database') from exc
            if prior!=[(MANIFEST_SHA,)]:raise ValueError('different snapshot: keep prior index and create generation')
        db.execute('pragma journal_mode=WAL')
        db.execute('pragma synchronous=FULL')
        db.execute('pragma cache_size=-4096')
        db.executescript('''CREATE TABLE IF NOT EXISTS snapshot(hash TEXT PRIMARY KEY,complete INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS imported(idx INTEGER PRIMARY KEY,sha TEXT,rows INTEGER);
        CREATE TABLE IF NOT EXISTS domains(id TEXT PRIMARY KEY,name TEXT,norm TEXT,scope TEXT,parent_id TEXT,use_case TEXT,payload TEXT NOT NULL,UNIQUE(parent_id,use_case));
        CREATE INDEX IF NOT EXISTS domain_norm ON domains(norm);
        CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id UNINDEXED,name,tokenize="unicode61 remove_diacritics 2");''')
        prior=db.execute('select hash from snapshot').fetchall()
        if prior and prior!=[(MANIFEST_SHA,)]:raise ValueError('different snapshot: keep prior index and create generation')
        with db:db.execute('insert or ignore into snapshot(hash) values(?)',(MANIFEST_SHA,))
        done=0
        for n,part in enumerate(m['parts']):
            previous=db.execute('select sha,rows from imported where idx=?',(n,)).fetchone()
            if previous:
                if previous!=(part['sha256'],part['rows']):raise ValueError('checkpoint corruption')
                continue
            with db:
                for d in rows(source,part):
                    if not IDENT.fullmatch(d['id']) or not isinstance(d['name'],str) or not d['name'] or len(d['name'])>500:raise ValueError('domain identity')
                    kind=scope(d);parent=d.get('parent_id');case=d.get('use_case')
                    if kind=='web_use_case':
                        if not parent or not case or d.get('automation') or d.get('families'):raise ValueError('derived lineage')
                    elif parent is not None or case is not None:raise ValueError('unexpected lineage')
                    db.execute('insert into domains values(?,?,?,?,?,?,?)',(d['id'],d['name'],normalized(d['name']),kind,parent,case,canonical(d).decode('utf-8')))
                    # Preserve original public API normalization for compatibility.
                    name=''.join(c for c in unicodedata.normalize('NFKD',d['name'].casefold()) if not unicodedata.combining(c))
                    db.execute('insert into search values(?,?)',(d['id'],name))
                db.execute('insert into imported values(?,?,?)',(n,part['sha256'],part['rows']))
            done+=1
            if stop_after is not None and done>=stop_after:return {'complete':False,'committed_parts':db.execute('select count(*) from imported').fetchone()[0]}
        total=m['rows']
        if db.execute('select count(*) from domains').fetchone()[0]!=total or db.execute('select count(*) from search').fetchone()[0]!=total:raise ValueError('index count')
        if db.execute("select count(*) from domains d left join domains p on d.parent_id=p.id where d.scope='web_use_case' and (p.id is null or p.scope='web_use_case')").fetchone()[0]:raise ValueError('orphan or nested web case')
        with db:db.execute('update snapshot set complete=1')
        return {'complete':True,'rows':total,'scope_counts':dict(db.execute('select scope,count(*) from domains group by scope')),'collision_groups':db.execute('select count(*) from (select norm from domains group by norm having count(*)>1)').fetchone()[0],'products_manufactured':0}

def legacy_query(dbpath,q='',after='',limit=30):
    """Standalone compatibility facade. Not wired to the live API or site."""
    if not 1<=limit<=100 or len(q)>160 or len(after)>256:raise ValueError('query bound')
    with closing(sqlite3.connect(pathlib.Path(dbpath).resolve().as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('select hash,complete from snapshot').fetchone()!=(MANIFEST_SHA,1):raise ValueError('incomplete index')
        norm=''.join(c for c in unicodedata.normalize('NFKD',q.casefold()) if not unicodedata.combining(c))
        tokens=re.findall(r'\w+',norm)
        if tokens:
            match=' AND '.join('"'+t+'"' for t in tokens)
            data=db.execute('select d.payload from search s join domains d on d.id=s.id where search match ? and d.id>? order by d.id limit ?',(match,after,limit+1)).fetchall()
        else:data=db.execute('select payload from domains where id>? order by id limit ?',(after,limit+1)).fetchall()
        items=[json.loads(r[0]) for r in data[:limit]]
        return {'items':[dict(d,status='Bientôt disponible',gammes=('Essentiel','Signature','Prestige')) for d in items],'next':items[-1]['id'] if len(data)>limit else None}

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=pathlib.Path,default=ROOT)
    parser.add_argument('--db',type=pathlib.Path,required=True,help='Dedicated private SQLite file outside repository')
    parser.add_argument('--build',action='store_true',required=True)
    args=parser.parse_args()
    print(json.dumps(ingest(args.root,args.db),ensure_ascii=False))
