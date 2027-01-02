"""Bounded, versioned professional activity evidence for TITAN.
France Travail ROME 4.0, edition 63 (2026-12-10), Licence Ouverte.
The activity is a design input, never a product, market demand claim or approval.
"""
from pathlib import Path
import gzip,hashlib,json,re,sqlite3,unicodedata

SOURCE_SHA='6ad8a0bfe80bae8e1b824a88ba713feb34510f507e5353a402f22e6c73eb8839'
SOURCE_ARCHIVE_SHA='bc6e114ee411cd80d158aec9de2b31897cb752a1c4d71ca0aa8e75c54ee7eb9e'
SOURCE_SNAPSHOT_SHA='b9d9c916fc23452d5a3688541de73de4fdb82386d8a4c8fcdf06be71580cf404'
SOURCE_EDITION=63
SOURCE_PATH=Path(__file__).resolve().parent/'sources'/'rome63-activities.jsonl.gz'
EXPECTED_COUNTS={'occupations':1923,'links':60517,'skills':18538}
MAX_COMPRESSED=4*1024*1024
MAX_LINE=128*1024
MAX_OCCUPATIONS=2500
BATCH=32
SLOT_INTERVAL=4
CODE=re.compile(r'[A-Z][0-9]{4}')
# High-precision documentary/data operations only. Physical procedures, clinical,
# weapon, security targeting, and personal decision tasks are not admitted here.
ACTION=re.compile(r'^(?:analyser|calculer|comparer|rapprocher|controler|verifier|etablir|suivre|planifier|classer|archiver|gerer|produire|organiser|consolider|mettre a jour|recenser|enregistrer|traiter|evaluer|preparer|optimiser|elaborer|centraliser|collecter|trier|documenter|actualiser|saisir|maintenir|definir)\b')
CONCRETE_ACTION=re.compile(r'^(?:calculer|comparer|rapprocher|controler|verifier|analyser|classer|planifier|recenser|enregistrer|suivre|actualiser|saisir)\b')
CONCRETE_OBJECT=re.compile(r'\b(?:quantite\w*|montant\w*|duree\w*|cout\w*|stock\w*|facture\w*|delai\w*|commande\w*|inventaire\w*|planning\w*|reservation\w*|registre\w*|document\w*|dossier\w*|echeance\w*|livraison\w*|budget\w*)\b')
DATA=re.compile(r'\b(?:donnee\w*|indicateur\w*|statistique\w*|facture\w*|stock\w*|commande\w*|devis|reservation\w*|planning\w*|document\w*|dossier\w*|inventaire\w*|cout\w*|budget\w*|tableau\w* de bord|rapport\w*|registre\w*|echeance\w*|livraison\w*|calendrier\w*|compt\w*|quantite\w*|ecart\w*|resultat\w*|information\w*|fichier\w*|suivi\w*|tracabilite|contrat\w*)\b')
EXCLUDED=re.compile(r'\b(?:arme\w*|munition\w*|missile\w*|explosi\w*|ciblag\w*|militaire\w*|combat\w*|drone\w*|prescri\w*|medicamen\w*|diagnostic medical|chirurgie\w*|patient\w*|traitement medical|ordre de bourse|trading|wager\w*|paris sportif\w*|credit personnel|surveillance electronique|identification biometrique\w*|reglage\w*|regler|ajuster|actionner|piloter un|commande centralisee|passer commande|passer une commande|effectuer un paiement|executer un paiement|acheter|programmer un automate|telecommander|declencher|prescrire)\b')

def plain(value):
 return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(c))

def candidate(activity,occupation):
 """Scheduling hint, not proof the activity can be implemented as software."""
 label=plain(activity['label']);context=plain(occupation['name']+' '+activity['label']+' '+activity['definition'])
 return bool(ACTION.search(label) and DATA.search(label) and not EXCLUDED.search(context))

def priority(activity):
 label=plain(activity['label']);return 0 if CONCRETE_ACTION.search(label) and CONCRETE_OBJECT.search(label) else 1

def init(db):
 db.executescript('''
 CREATE TABLE IF NOT EXISTS rome_evidence_cursor(revision TEXT PRIMARY KEY,position INTEGER NOT NULL,complete INTEGER NOT NULL);
 CREATE TABLE IF NOT EXISTS rome_evidence_occupations(revision TEXT NOT NULL,code TEXT NOT NULL,name TEXT NOT NULL,definition TEXT NOT NULL,PRIMARY KEY(revision,code));
 CREATE TABLE IF NOT EXISTS rome_evidence_activities(revision TEXT NOT NULL,code TEXT NOT NULL,skill INTEGER NOT NULL,label TEXT NOT NULL,definition TEXT NOT NULL,group_name TEXT NOT NULL,digital INTEGER NOT NULL,core INTEGER NOT NULL,eligible INTEGER NOT NULL,priority INTEGER NOT NULL,PRIMARY KEY(revision,code,skill));
 CREATE INDEX IF NOT EXISTS rome_evidence_candidates ON rome_evidence_activities(revision,eligible,skill,code);
 CREATE TABLE IF NOT EXISTS rome_activity_design(need_id TEXT PRIMARY KEY,revision TEXT NOT NULL,code TEXT NOT NULL,skill INTEGER NOT NULL,source_sha TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'queued',UNIQUE(revision,skill));
 CREATE TABLE IF NOT EXISTS rome_activity_schedule(singleton INTEGER PRIMARY KEY CHECK(singleton=1),slot INTEGER NOT NULL CHECK(slot BETWEEN 0 AND 3));
 INSERT OR IGNORE INTO rome_activity_schedule VALUES(1,0);
 ''')

def checked_text(x,n,empty=False):
 if not isinstance(x,str) or len(x)>n or (not x and not empty) or x!=x.strip() or any(ord(c)<32 or ord(c)==127 for c in x):raise ValueError('invalid official source text')
 return x

def checked_record(r):
 if not isinstance(r,dict) or set(r)!={'code','name','definition','activities'} or not isinstance(r['code'],str) or not CODE.fullmatch(r['code']):raise ValueError('invalid occupation record')
 checked_text(r['name'],200);checked_text(r['definition'],4000,True)
 if not isinstance(r['activities'],list) or not 1<=len(r['activities'])<=500:raise ValueError('invalid activity list')
 prev=-1
 for a in r['activities']:
  if not isinstance(a,dict) or set(a)!={'id','label','definition','group','digital','core'} or type(a['id']) is not int or not prev<a['id']<=10**7 or type(a['digital']) is not bool or type(a['core']) is not bool:raise ValueError('invalid activity record')
  prev=a['id'];checked_text(a['label'],500);checked_text(a['definition'],1000,True);checked_text(a['group'],200)
 return r

def checked_line(f):
 raw=f.readline(MAX_LINE+1)
 if not raw:return None
 if len(raw)>MAX_LINE or not raw.endswith(b'\n'):raise ValueError('official record too long or truncated')
 return json.loads(raw)

def digest_file(path,maximum):
 if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=maximum:raise ValueError('invalid source file')
 h=hashlib.sha256()
 with path.open('rb') as r:
  for chunk in iter(lambda:r.read(256*1024),b''):h.update(chunk)
 return h.hexdigest()

def counts(db):
 init(db)
 return {'occupations':db.execute('SELECT count(*) FROM rome_evidence_occupations WHERE revision=?',(SOURCE_SHA,)).fetchone()[0], 'links':db.execute('SELECT count(*) FROM rome_evidence_activities WHERE revision=?',(SOURCE_SHA,)).fetchone()[0], 'skills':db.execute('SELECT count(DISTINCT skill) FROM rome_evidence_activities WHERE revision=?',(SOURCE_SHA,)).fetchone()[0], 'eligible_activity_links':db.execute('SELECT count(*) FROM rome_evidence_activities WHERE revision=? AND eligible=1',(SOURCE_SHA,)).fetchone()[0], 'eligible_distinct_skills':db.execute('SELECT count(DISTINCT skill) FROM rome_evidence_activities WHERE revision=? AND eligible=1',(SOURCE_SHA,)).fetchone()[0], 'design_candidates':db.execute('SELECT count(*) FROM rome_activity_design WHERE revision=?',(SOURCE_SHA,)).fetchone()[0], 'market_demand_verified':False,'source_is_product':False}

def sync(db,root,limit=BATCH):
 """Import a bounded group of exact evidence rows, preserving source and progress."""
 path=Path(root)/'flux/factory/sources/rome63-activities.jsonl.gz'
 if not path.exists():return {'status':'source_missing'}
 if digest_file(path,MAX_COMPRESSED)!=SOURCE_SHA:return {'status':'source_integrity_failed'}
 init(db);cursor=db.execute('SELECT position,complete FROM rome_evidence_cursor WHERE revision=?',(SOURCE_SHA,)).fetchone();position,complete=cursor or (0,0)
 if complete:return {'status':'complete','processed':position,'new_occupations':0,'new_links':0}
 if not 0<=position<=EXPECTED_COUNTS['occupations']:raise ValueError('invalid cursor')
 limit=max(1,min(BATCH,int(limit)));rows=[]
 with gzip.open(path,'rb') as f:
  header=checked_line(f)
  if not isinstance(header,dict) or header.get('schema')!=1 or header.get('snapshot_sha256')!=SOURCE_SNAPSHOT_SHA or header.get('counts')!=EXPECTED_COUNTS or header.get('provenance',{}).get('archive_sha256')!=SOURCE_ARCHIVE_SHA or header['provenance'].get('edition')!=SOURCE_EDITION:raise ValueError('unverified ROME header')
  for _ in range(position):
   if checked_line(f) is None:raise ValueError('source ended before cursor')
  for _ in range(min(limit,EXPECTED_COUNTS['occupations']-position)):
   row=checked_line(f)
   if row is None:raise ValueError('source ended early')
   rows.append(checked_record(row))
  end=position+len(rows);complete=end==EXPECTED_COUNTS['occupations']
  if complete and checked_line(f) is not None:raise ValueError('unexpected extra occupation')
 new_o=0;new_l=0
 with db:
  for r in rows:
   new_o+=db.execute('INSERT OR IGNORE INTO rome_evidence_occupations VALUES(?,?,?,?)',(SOURCE_SHA,r['code'],r['name'],r['definition'])).rowcount
   for a in r['activities']:
    new_l+=db.execute('INSERT OR IGNORE INTO rome_evidence_activities VALUES(?,?,?,?,?,?,?,?,?,?)',(SOURCE_SHA,r['code'],a['id'],a['label'],a['definition'],a['group'],int(a['digital']),int(a['core']),int(candidate(a,r)),priority(a))).rowcount
  if complete:
   actual={'occupations':db.execute('SELECT count(*) FROM rome_evidence_occupations WHERE revision=?',(SOURCE_SHA,)).fetchone()[0], 'links':db.execute('SELECT count(*) FROM rome_evidence_activities WHERE revision=?',(SOURCE_SHA,)).fetchone()[0],'skills':db.execute('SELECT count(DISTINCT skill) FROM rome_evidence_activities WHERE revision=?',(SOURCE_SHA,)).fetchone()[0]}
   if actual!=EXPECTED_COUNTS:raise ValueError('official source coverage mismatch')
  db.execute('INSERT OR REPLACE INTO rome_evidence_cursor VALUES(?,?,?)',(SOURCE_SHA,end,int(complete)))
 return {'status':'complete' if complete else 'importing','processed':end,'new_occupations':new_o,'new_links':new_l,'source_edition':SOURCE_EDITION,'market_demand_verified':False}

def verified_rome_record(code,skill):
 """Membership in immutable official evidence, not just self-consistent DB rows."""
 if digest_file(SOURCE_PATH,MAX_COMPRESSED)!=SOURCE_SHA:return None
 with gzip.open(SOURCE_PATH,'rb') as f:
  head=checked_line(f)
  if not isinstance(head,dict) or head.get('counts')!=EXPECTED_COUNTS:return None
  for _ in range(EXPECTED_COUNTS['occupations']):
   row=checked_line(f)
   if row is None:return None
   if row.get('code')!=code:continue
   for a in row['activities']:
    if a['id']==skill and candidate(a,row):return row,a
   return None
 return None

def rome_source_context(db,need_id):
 """Return exact evidence for a queued design, if both source and need remain intact."""
 if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_design'").fetchone():return None
 r=db.execute('''SELECT d.revision,d.code,d.skill,d.source_sha,o.name,o.definition,a.label,a.definition,a.group_name,a.digital,a.core,n.occupation,n.title,n.benefit,n.source_revision
 FROM rome_activity_design d JOIN rome_evidence_occupations o ON o.revision=d.revision AND o.code=d.code
 JOIN rome_evidence_activities a ON a.revision=d.revision AND a.code=d.code AND a.skill=d.skill
 JOIN discovery_needs n ON n.id=d.need_id WHERE d.need_id=?''',(need_id,)).fetchone()
 if r is None or r[0]!=SOURCE_SHA or r[3]!=SOURCE_SHA:return None
 _,code,skill,_,name,occ_def,label,skill_def,group,digital,core,occ,title,benefit,revision=r
 expected_source='rome63:'+SOURCE_SHA
 expected_key=hashlib.sha256(json.dumps(['rome-activity',code,skill,label,skill_def or label],ensure_ascii=False).encode()).hexdigest()
 if (need_id,occ,title,benefit,revision)!=(expected_key,code,label,skill_def or label,expected_source):return None
 proof=verified_rome_record(code,skill)
 if proof is None:return None
 o,a=proof
 if (o['name'],o['definition'],a['label'],a['definition'],a['group'],a['digital'],a['core'])!=(name,occ_def,label,skill_def,group,bool(digital),bool(core)):return None
 return {'title':name,'activities':occ_def,'activity_evidence':{'source':'France Travail ROME 4.0 v63','occupation_code':code,'skill_code':skill,'label':label,'definition':skill_def,'group':group,'digital_transition':bool(digital),'core_activity':bool(core),'market_demand_verified':False}}

def admit_next(db):
 """One distinct official skill per bounded opportunity, no invented requirements."""
 init(db)
 db.execute('CREATE TABLE IF NOT EXISTS discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
 # Do not stack another official task while one is awaiting a first proposal.
 if db.execute('SELECT 1 FROM rome_activity_design WHERE status=\'queued\' LIMIT 1').fetchone():return None
 row=db.execute('''WITH skill_frequency AS (SELECT skill,count(*) AS frequency FROM rome_evidence_activities WHERE revision=? AND eligible=1 GROUP BY skill),
 occupation_effort AS (SELECT code,count(*) AS attempts FROM rome_activity_design WHERE revision=? GROUP BY code)
 SELECT a.code,a.skill,a.label,a.definition FROM rome_evidence_activities a JOIN skill_frequency f ON f.skill=a.skill LEFT JOIN occupation_effort e ON e.code=a.code
 WHERE a.revision=? AND a.eligible=1 AND NOT EXISTS(SELECT 1 FROM rome_activity_design d WHERE d.revision=a.revision AND d.skill=a.skill)
 ORDER BY a.priority,COALESCE(e.attempts,0),f.frequency,a.digital DESC,a.core DESC,a.skill,a.code LIMIT 1''',(SOURCE_SHA,SOURCE_SHA,SOURCE_SHA)).fetchone()
 if row is None:return None
 code,skill,label,definition=row;benefit=definition or label;key=hashlib.sha256(json.dumps(['rome-activity',code,skill,label,benefit],ensure_ascii=False).encode()).hexdigest()
 with db:
  existing=db.execute('SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone()
  if existing is not None and existing!=(code,label,benefit,'rome63:'+SOURCE_SHA):return None
  db.execute('INSERT OR IGNORE INTO discovery_needs VALUES(?,?,?,?,?)',(key,code,label,benefit,'rome63:'+SOURCE_SHA))
  db.execute('INSERT OR IGNORE INTO rome_activity_design VALUES(?,?,?,?,?,\'queued\')',(key,SOURCE_SHA,code,skill,SOURCE_SHA))
 return key

def mark_rome_attempt(db,key):
 if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_design'").fetchone():
  with db:db.execute("UPDATE rome_activity_design SET status='attempted' WHERE need_id=? AND status='queued'",(key,))

def rome_queued_candidate(db):
 if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_design'").fetchone():return None
 r=db.execute("SELECT need_id FROM rome_activity_design WHERE status='queued' ORDER BY rowid LIMIT 1").fetchone()
 key=r[0] if r else admit_next(db)
 if key is None:return None
 context=source_context(db,key)
 if context is None:return None
 n=db.execute('SELECT title,benefit,occupation FROM discovery_needs WHERE id=?',(key,)).fetchone()
 return (key,n[0],n[1],'rome_official',n[2])

def is_rome_official(db,key):
 return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_design'").fetchone() and db.execute('SELECT 1 FROM rome_activity_design WHERE need_id=?',(key,)).fetchone())

def schedule_position(db,limit):
 if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_schedule'").fetchone():return None
 slot=db.execute('SELECT slot FROM rome_activity_schedule WHERE singleton=1').fetchone()[0]
 position=(2-slot)%SLOT_INTERVAL
 return position if position<limit else None

def charge_slot(db):
 if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_schedule'").fetchone():
  with db:db.execute('UPDATE rome_activity_schedule SET slot=(slot+1)%? WHERE singleton=1',(SLOT_INTERVAL,))


def sync_all(db,root,should_continue=lambda:True):
 """The existing source budget is shared, not multiplied. Separate namespaces."""
 import titan_esco_admission as esco
 import titan_esco_evidence_registry as esco_registry
 import titan_web_source_registry as web_registry
 import titan_onet_evidence_registry as onet_registry
 import titan_source_relations as relations
 sources=Path(root)/'flux/factory/sources'
 result={}
 def safely(name,callback):
  if not should_continue():result[name]={'status':'resource_deferred'};return
  try:result[name]=callback()
  except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as exc:result[name]={'status':'deferred','error':type(exc).__name__}
 # At most 32 source records across all streams, including alias batches and crosswalk context.
 safely('rome',lambda:sync(db,root,limit=12))
 rome_used=result['rome'].get('new_occupations',0)
 old_esco=db.execute('SELECT position FROM esco_cursor WHERE revision=?',(esco.SOURCE_SHA,)).fetchone() if db.execute("SELECT 1 FROM sqlite_master WHERE name='esco_cursor'").fetchone() else None
 prior_esco=old_esco[0] if old_esco else 0
 safely('esco',lambda:esco_registry.sync(db,sources/'esco121-fr-activities.jsonl.gz',esco.SOURCE_SHA,esco.SOURCE_COUNTS,limit=20-rome_used))
 esco_used=max(0,result['esco'].get('processed',prior_esco)-prior_esco)
 safely('onet',lambda:onet_registry.sync_next(db,root,limit=28-rome_used-esco_used))
 onet_used=result['onet'].get('new_profiles',0)
 available=32-rome_used-esco_used-onet_used
 # Two context-only relations in the ordinary source budget, with unused CPA
 # slots redistributed after the independent economic classification completes.
 relations_done=bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='relationship_cursors'").fetchone() and db.execute('SELECT count(*) FROM relationship_cursors WHERE complete=1').fetchone()[0]==2)
 reserve=0 if relations_done else min(2,max(0,available-1))
 old_web=db.execute('SELECT position FROM web_cpa_cursor WHERE source_revision=?',(web_registry.SOURCE_SHA,)).fetchone() if db.execute("SELECT 1 FROM sqlite_master WHERE name='web_cpa_cursor'").fetchone() else None
 prior_web=old_web[0] if old_web else 0
 safely('web_cpa',lambda:web_registry.sync(db,sources/'cpa22-fr-economic-context.jsonl.gz',limit=available-reserve))
 web_used=max(0,result['web_cpa'].get('processed',prior_web)-prior_web)
 if relations_done:
  result['crosswalk_context']=relations.metrics(db)
 elif available>web_used:
  safely('crosswalk_context',lambda:relations.sync_next(db,root,limit=available-web_used))
 else:result['crosswalk_context']={'status':'budget_deferred'}
 return result

def official_exclusion(db):
 """No official activity enters the normal heuristic or unreviewed route."""
 parts=[]
 if 'source_revision' in {x[1] for x in db.execute('PRAGMA table_info(discovery_needs)')}:
  parts.append("AND COALESCE(n.source_revision,'') NOT LIKE 'rome63:%' AND COALESCE(n.source_revision,'') NOT LIKE 'esco121:%' AND COALESCE(n.source_revision,'') NOT LIKE 'onet31.1:%'")
 for table in ('rome_activity_design','esco_activity_design','onet_activity_design'):
  if db.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():parts.append(f'AND NOT EXISTS (SELECT 1 FROM {table} od WHERE od.need_id=n.id)')
 return ' '.join(parts)

def is_official(db,key):
 import titan_esco_admission as esco
 import titan_onet_admission as onet
 if is_rome_official(db,key) or esco.is_official(db,key) or onet.is_official(db,key):return True
 if 'source_revision' in {x[1] for x in db.execute('PRAGMA table_info(discovery_needs)')}:
  row=db.execute('SELECT source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone()
  return bool(row and isinstance(row[0],str) and row[0].startswith('rome63:'))
 return False

def source_context(db,key):
 import titan_esco_admission as esco
 import titan_onet_admission as onet
 try:
  if onet.is_official(db,key):return onet.source_context(db,key,onet.SOURCE_PATH)
  if esco.is_official(db,key):return esco.source_context(db,key,esco.SOURCE_PATH)
  return rome_source_context(db,key)
 except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):return None

def source_turn(db):
 db.execute("CREATE TABLE IF NOT EXISTS official_source_turn(singleton INTEGER PRIMARY KEY CHECK(singleton=1),next_source TEXT NOT NULL CHECK(next_source IN ('rome','esco')))")
 db.execute("INSERT OR IGNORE INTO official_source_turn VALUES(1,'rome')")
 return db.execute('SELECT next_source FROM official_source_turn WHERE singleton=1').fetchone()[0]

def onet_due(db):
 db.execute('CREATE TABLE IF NOT EXISTS official_onet_slot(singleton INTEGER PRIMARY KEY CHECK(singleton=1),other_attempts INTEGER NOT NULL CHECK(other_attempts BETWEEN 0 AND 2))')
 db.execute('INSERT OR IGNORE INTO official_onet_slot VALUES(1,0)')
 return db.execute('SELECT other_attempts FROM official_onet_slot WHERE singleton=1').fetchone()[0]>=2

def queued_candidate(db):
 import titan_esco_admission as esco
 import titan_onet_admission as onet
 # Resume a queued source first (including an interrupted original ROME task).
 # An invalid/tampered queue can never be sent but cannot starve the other stream.
 def queued(table):
  return bool(db.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone() and db.execute(f"SELECT 1 FROM {table} WHERE status='queued' LIMIT 1").fetchone())
 def esco_candidate():
  if not db.execute("SELECT 1 FROM sqlite_master WHERE name='esco_cursor'").fetchone():return None
  try:return esco.queued_candidate(db,esco.SOURCE_PATH)
  except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):return None
 preferred=source_turn(db)
 ordered=['rome','esco'] if preferred=='rome' else ['esco','rome']
 # Preserve the old alternating ROME/ESCO slot and give O*NET at most
 # one ordinary opportunity after two attempts. If others exhausted, use idle.
 ordered=(['onet']+ordered) if onet_due(db) else (ordered+['onet'])
 def onet_candidate():
  try:return onet.queued_candidate(db,onet.SOURCE_PATH)
  except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):return None
 existing=[kind for kind in ordered if queued(kind+'_activity_design')]
 for kind in existing+[kind for kind in ordered if kind not in existing]:
  row=rome_queued_candidate(db) if kind=='rome' else esco_candidate() if kind=='esco' else onet_candidate()
  if row is not None:return row
 return None

def mark_attempt(db,key):
 import titan_esco_admission as esco
 import titan_onet_admission as onet
 if onet.is_official(db,key):
  onet.mark_attempt(db,key);onet_due(db)
  with db:db.execute("UPDATE official_onet_slot SET other_attempts=0 WHERE singleton=1")
  return
 if esco.is_official(db,key):
  esco.mark_attempt(db,key);target='rome'
 elif is_rome_official(db,key):
  mark_rome_attempt(db,key);target='esco'
 else:return
 source_turn(db);onet_due(db)
 with db:
  db.execute('UPDATE official_source_turn SET next_source=? WHERE singleton=1',(target,))
  db.execute('UPDATE official_onet_slot SET other_attempts=min(other_attempts+1,2) WHERE singleton=1')
