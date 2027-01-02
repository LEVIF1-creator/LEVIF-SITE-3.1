"""Version-pinned official crosswalk context, never occupation identity or product admission.
Import uses the shared source budget and persists progress transactionally. The
historical relation label is deliberately not exposed as a current equivalence.
"""
import gzip,hashlib,json,re
from pathlib import Path
from titan_esco_evidence_registry import OCC
from onet_activity_filter import CODE as ONET

ROOT=Path(__file__).resolve().parent/'sources'
SOURCES={
 'occupation':('esco_onet_historical_relations.jsonl.gz','b58bfb3d79d6d394fc8599081a81ba5f300d720cde264c65b3443180d7a9aaac',4253,'onet_esco_relations'),
 'economic':('esco_nace_web_context_relations.jsonl.gz','767854ea07cf73a765de9a59571be89cad8866e20e21da684891235161137d32',4564,'esco_nace_relations')}
ISCO=re.compile(r'http://data\.europa\.eu/esco/isco/C[0-9]{1,4}')
NACE={'section':r'[A-V]','division':r'[A-V][0-9]{2}','group':r'[A-V][0-9]{2}\.[0-9]','class':r'[A-V][0-9]{2}\.[0-9]{2}'}
MAX_LINE=8192;MAX_FILE=500_000;BATCH=32

def init(db):
 db.execute("""CREATE TABLE IF NOT EXISTS historic_occupation_relations(code TEXT NOT NULL,uri TEXT NOT NULL,relation TEXT NOT NULL,endpoint TEXT NOT NULL,admission TEXT NOT NULL CHECK(admission='historical_relation_only'),PRIMARY KEY(code,uri,relation))""")
 db.execute('CREATE INDEX IF NOT EXISTS historic_relation_uri ON historic_occupation_relations(uri,code)')
 db.execute("""CREATE TABLE IF NOT EXISTS economic_context_relations(uri TEXT NOT NULL,nace TEXT NOT NULL,level TEXT NOT NULL,admission TEXT NOT NULL CHECK(admission='economic_context_relation_only'),PRIMARY KEY(uri,nace))""")
 db.execute('CREATE INDEX IF NOT EXISTS economic_relation_nace ON economic_context_relations(nace,uri)')
 db.execute('CREATE TABLE IF NOT EXISTS relationship_cursors(source TEXT PRIMARY KEY,position INTEGER NOT NULL,complete INTEGER NOT NULL CHECK(complete IN (0,1)))')
 db.execute('CREATE TABLE IF NOT EXISTS relationship_turn(singleton INTEGER PRIMARY KEY CHECK(singleton=1),next_source TEXT NOT NULL CHECK(next_source IN (\'occupation\',\'economic\')))')

def cursor(db,kind):
 return db.execute('SELECT position,complete FROM relationship_cursors WHERE source=?',(kind,)).fetchone() or (0,0)

def line(f):
 b=f.readline(MAX_LINE+1)
 if not b:return None
 if len(b)>MAX_LINE or not b.endswith(b'\n'):raise ValueError('bad relation line')
 x=json.loads(b)
 if not isinstance(x,dict):raise ValueError('bad relation record')
 return x

def checked_file(root,kind):
 filename,digest,count,field=SOURCES[kind];path=Path(root)/filename
 if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=MAX_FILE:raise ValueError('relation source unavailable')
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(128*1024),b''):h.update(b)
 if h.hexdigest()!=digest:raise ValueError('relation source changed')
 return path,count,field

def validated_occupation(x):
 if set(x)!={'admission','automatically_equivalent','esco121_endpoint','esco_or_isco_uri','onet31_1_code_title_unchanged','onet_soc2019','relation','source_version'}:raise ValueError('relation schema')
 code,uri,rel,endpoint=x['onet_soc2019'],x['esco_or_isco_uri'],x['relation'],x['esco121_endpoint']
 if not isinstance(code,str) or not ONET.fullmatch(code) or not isinstance(uri,str) or x['source_version']!='ESCO1.1.0 / O*NET-SOC2019 Sep2022':raise ValueError('relation provenance')
 if endpoint=='isco_group_reference':valid=bool(ISCO.fullmatch(uri) and rel=='exactISCO')
 else:valid=bool(endpoint in ('current_esco_occupation','historic_esco_uri_not_in_current_snapshot') and OCC.fullmatch(uri) and rel in ('broadMatch','closeMatch','exactMatch','narrowMatch'))
 if not valid or x['automatically_equivalent'] is not False or x['onet31_1_code_title_unchanged'] is not True or x['admission']!='historical_relation_only':raise ValueError('not current identity')
 return code,uri,rel,endpoint,x['admission']

def validated_economic(x):
 if set(x)!={'admission','esco121_uri_present','esco_uri','nace_level','nace_rev2_1_code','naf2025_hierarchy_code_present','product_inferred','source_version','web_requirement_inferred'}:raise ValueError('relation schema')
 uri,nace,level=x['esco_uri'],x['nace_rev2_1_code'],x['nace_level']
 if not isinstance(uri,str) or not OCC.fullmatch(uri) or level not in NACE or not isinstance(nace,str) or not re.fullmatch(NACE[level],nace) or x['source_version']!='ESCO1.2 / NACE2.1':raise ValueError('invalid economic context')
 if x['web_requirement_inferred'] is not False or x['product_inferred'] is not False or x['esco121_uri_present'] is not True or x['naf2025_hierarchy_code_present'] is not True or x['admission']!='economic_context_relation_only':raise ValueError('not website demand')
 return uri,nace,level,x['admission']

def metrics(db):
 init(db)
 o,od=cursor(db,'occupation');e,ed=cursor(db,'economic')
 return {'occupation_relations':o,'economic_relations':e,'processed':o+e,'complete':bool(od and ed),'occupations_merged':0,'website_needs_admitted':0,'products_manufactured':0,'market_demand_verified':False,'counts_scope':'crosswalk_relationships_only'}

def sync(db,kind,limit=BATCH,source_dir=ROOT):
 if kind not in SOURCES or type(limit) is not int or limit<=0:raise ValueError('invalid bounded relation budget')
 init(db);pos,done=cursor(db,kind);path,count,field=checked_file(source_dir,kind)
 if not 0<=pos<=count or bool(done)!=(pos==count):raise ValueError('invalid relation cursor')
 if done:return metrics(db)
 table='historic_occupation_relations' if kind=='occupation' else 'economic_context_relations'
 if db.execute('SELECT count(*) FROM '+table).fetchone()[0]!=pos:raise ValueError('relation cursor not equal to stored rows')
 with gzip.open(path,'rb') as f:
  h=line(f)
  if h is None or h.get('schema')!=1 or h.get('counts',{}).get(field)!=count or h.get('provenance',{}).get('official_crosswalks')!='https://esco.ec.europa.eu/en/use-esco/other-crosswalks':raise ValueError('relation source header')
  for _ in range(pos):
   if line(f) is None:raise ValueError('truncated cursor')
  with db:
   for _ in range(min(BATCH,limit,count-pos)):
    x=line(f)
    if x is None:raise ValueError('truncated relation stream')
    if kind=='occupation':db.execute('INSERT INTO historic_occupation_relations VALUES(?,?,?,?,?)',validated_occupation(x))
    else:db.execute('INSERT INTO economic_context_relations VALUES(?,?,?,?)',validated_economic(x))
    pos+=1
   done=pos==count
   if done and line(f) is not None:raise ValueError('extra relation rows')
   db.execute('INSERT OR REPLACE INTO relationship_cursors VALUES(?,?,?)',(kind,pos,int(done)))
 return metrics(db)

def sync_next(db,root,limit=BATCH):
 if type(limit) is not int or limit<=0:raise ValueError('invalid relation budget')
 init(db);before=metrics(db);turn=db.execute('SELECT next_source FROM relationship_turn WHERE singleton=1').fetchone()
 preferred=turn[0] if turn else 'occupation'
 order=(preferred,'economic' if preferred=='occupation' else 'occupation');remaining=min(limit,BATCH)
 for kind in order:
  if not remaining or cursor(db,kind)[1]:continue
  # Alternate between the two independent contexts when both are incomplete.
  allot=remaining if cursor(db,order[1])[1] or kind==order[1] else max(1,remaining//2)
  old=cursor(db,kind)[0];sync(db,kind,allot,Path(root)/'flux/factory/sources');remaining-=cursor(db,kind)[0]-old
  with db:db.execute('INSERT OR REPLACE INTO relationship_turn VALUES(1,?)',('economic' if kind=='occupation' else 'occupation',))
 after=metrics(db);return {**after,'new_relations':after['processed']-before['processed']}

def lookup_occupation(db,code,limit=32):
 if not isinstance(code,str) or not ONET.fullmatch(code) or type(limit) is not int or not 1<=limit<=100:raise ValueError('invalid contextual lookup')
 init(db)
 return [{'historical_uri':u,'relation':r,'endpoint':e,'automatically_equivalent':False} for u,r,e in db.execute('SELECT uri,relation,endpoint FROM historic_occupation_relations WHERE code=? ORDER BY uri,relation LIMIT ?',(code,limit))]

def lookup_economic(db,uri,limit=32):
 if not isinstance(uri,str) or not OCC.fullmatch(uri) or type(limit) is not int or not 1<=limit<=100:raise ValueError('invalid contextual lookup')
 init(db)
 return [{'economic_context':n,'classification_level':l,'website_need_inferred':False} for n,l in db.execute('SELECT nace,level FROM economic_context_relations WHERE uri=? ORDER BY nace LIMIT ?',(uri,limit))]
