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

def source_context(db,need_id):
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

def mark_attempt(db,key):
 if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_design'").fetchone():
  with db:db.execute("UPDATE rome_activity_design SET status='attempted' WHERE need_id=? AND status='queued'",(key,))

def queued_candidate(db):
 if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_design'").fetchone():return None
 r=db.execute("SELECT need_id FROM rome_activity_design WHERE status='queued' ORDER BY rowid LIMIT 1").fetchone()
 key=r[0] if r else admit_next(db)
 if key is None:return None
 context=source_context(db,key)
 if context is None:return None
 n=db.execute('SELECT title,benefit,occupation FROM discovery_needs WHERE id=?',(key,)).fetchone()
 return (key,n[0],n[1],'rome_official',n[2])

def is_official(db,key):
 return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_design'").fetchone() and db.execute('SELECT 1 FROM rome_activity_design WHERE need_id=?',(key,)).fetchone())

def schedule_position(db,limit):
 if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_schedule'").fetchone():return None
 slot=db.execute('SELECT slot FROM rome_activity_schedule WHERE singleton=1').fetchone()[0]
 position=(2-slot)%SLOT_INTERVAL
 return position if position<limit else None

def charge_slot(db):
 if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rome_activity_schedule'").fetchone():
  with db:db.execute('UPDATE rome_activity_schedule SET slot=(slot+1)%? WHERE singleton=1',(SLOT_INTERVAL,))
