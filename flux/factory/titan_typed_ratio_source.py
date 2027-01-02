"""Exact public needs for a reusable typed binary measure; one contract identity.
A source match is only a proposal. Independent symbolic review and ordinary
fixture/queue manufacturing remain mandatory. No inferred commercial approval.
"""
import hashlib,json,re,time
from pathlib import Path
import titan_typed_ratio as ratio
SOURCE=Path(__file__).resolve().parents[2]/'flux/metiers/systems.json';MAX_SOURCE=8*1024*1024
# Historical source mappings retained exactly for existing proof certificates.
# New matches are derived by the semantic grammar, not by occupation identity.
REQUIREMENTS=(
 ('D1502','Bilan rayons vides','Après campagne de relevés datés, compte observations par créneau et proportion de vides.','créneau de relevé daté','rayon déclaré vide'),
 ('D1414','Taux de revues clôturées par zone','Calculer le taux de clôture des dossiers de revue par zone','zone de revue','dossier de revue déclaré clôturé'),
 ('I1325','Proportion de dossiers classés par portefeuille','Calculer le taux de statuts administratifs déclarés classés, sans valider le contenu.','portefeuille administratif déclaré','dossier déclaré classé'))
_CACHE_HASH=None;_CACHE_ROWS={}
# Complete, bounded title and benefit grammar. Refuse ambiguous, simulated,
# personal or target/threshold requests; no sampling based on a specific job ID.
LABEL=r'[a-zàâçéèêëîïôùûüÿœ-]+'
GENERAL_TITLE=re.compile(rf'Proportion de dossiers(?: de ({LABEL}(?: {LABEL}){{0,4}}))? classés par ({LABEL}(?: {LABEL}){{0,4}})',re.I)
SAFE_TAILS=(
 'sans agir sur un dossier','sans agir sur les dossiers',
 'sans modifier ni valider un dossier',
 'sans créer ni modifier de statut',
 'aucun contrôle de contenu ni modification de statut',
 'aucun suivi individuel ni modification',
 'sans interagir avec des équipements',
)
GENERAL_BENEFIT=re.compile(r'Calcul(?:er|e) la part des statuts déclarés classés(?:\s*[,;]?\s+(?:'+ '|'.join(re.escape(x) for x in SAFE_TAILS)+r'))?\.?',re.I)
def general_roles(title,benefit):
 if not isinstance(title,str) or not isinstance(benefit,str):return None
 t=' '.join(title.strip().split());b=' '.join(benefit.strip().split())
 match=GENERAL_TITLE.fullmatch(t)
 if not match or not GENERAL_BENEFIT.fullmatch(b):return None
 qualifier,group=match.groups();event='dossier'+(' de '+qualifier.casefold() if qualifier else '')+' déclaré classé';group='groupe déclaré : '+group.casefold()
 if max(len(event),len(group))>80:return None
 return role_mapping(group,event)

def role_mapping(group,event):return {'input_roles':[event],'result_role':'proportion exacte des statuts déclarés connus','group_role':group,'unit_role':'unité identique déclarée','trace_role':'statut explicitement observé'}
def source_rows():
 global _CACHE_HASH,_CACHE_ROWS
 if not SOURCE.is_file() or SOURCE.is_symlink() or not 0<SOURCE.stat().st_size<=MAX_SOURCE:return {}
 h=hashlib.sha256();size=0
 with SOURCE.open('rb') as f:
  for b in iter(lambda:f.read(128*1024),b''):
   size+=len(b)
   if size>MAX_SOURCE:return {}
   h.update(b)
 digest=h.hexdigest()
 if digest==_CACHE_HASH:return _CACHE_ROWS
 raw=SOURCE.read_bytes()
 if len(raw)>MAX_SOURCE or hashlib.sha256(raw).hexdigest()!=digest:return {}
 doc=json.loads(raw);result={}
 if not isinstance(doc,dict):return {}
 legacy={(job,title,benefit):role_mapping(group,event) for job,title,benefit,group,event in REQUIREMENTS}
 count=0
 for job,items in doc.items():
  if not isinstance(job,str) or not isinstance(items,list):return {}
  seen={}
  for x in items:
   count+=1
   if count>50000 or not isinstance(x,dict):return {}
   title,benefit=x.get('title'),x.get('benefit')
   if not isinstance(title,str) or not isinstance(benefit,str):continue
   pair=(title,benefit);seen[pair]=seen.get(pair,0)+1
  for (title,benefit),copies in seen.items():
   if copies!=1:continue
   mapping=legacy.get((job,title,benefit)) or general_roles(title,benefit)
   if mapping is None:continue
   key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
   result[key]=(job,title,benefit,digest,mapping)
 _CACHE_HASH=digest;_CACHE_ROWS=result
 return result

def init(db):
 db.execute('''CREATE TABLE IF NOT EXISTS ecc_typed_ratio_attempts(need_id TEXT PRIMARY KEY,proposal_sha256 TEXT NOT NULL,source_revision TEXT NOT NULL,original_source_revision TEXT NOT NULL,prior_status TEXT NOT NULL,prior_attempts INTEGER NOT NULL,prior_retry_after REAL NOT NULL,prior_local_revision INTEGER NOT NULL)''')
def marker_exists(db,key):
 return bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='ecc_typed_ratio_attempts'").fetchone() and db.execute('SELECT 1 FROM ecc_typed_ratio_attempts WHERE need_id=?',(key,)).fetchone())
def matches(db,key,digest,raw,context):
 import titan_local_design as design
 source=source_rows().get(key)
 if source is None or not marker_exists(db,key):return False
 marker=db.execute('SELECT source_revision,original_source_revision FROM ecc_typed_ratio_attempts WHERE need_id=? AND proposal_sha256=?',(key,digest)).fetchone()
 if marker is None:return False
 job,title,benefit,rev,mapping=source;stored=db.execute('SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone();spec={'kind':ratio.KIND,'program':ratio.synthesize()}
 expected={'occupation':job,'title':title,'benefit':benefit,'role_mapping':mapping}
 return bool(isinstance(marker[0],str) and re.fullmatch(r'[0-9a-f]{64}',marker[0]) and stored==(job,title,benefit,marker[1]) and context==expected and raw==design.canonical_candidate(spec) and digest==design.review_digest(raw,design.validate_role_mapping(spec,mapping)))

def possible_duplicate(db,identity):
 """Be conservative about a previously approved grouped rate, not just SHA.
 A same-meaning rounded mean of one binary measure is not a new product.
 Other validated statistical/forecasting workflows are distinct.
 """
 for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status IN ('design_approved','review_required','fixture_passed')"):
  if key==identity:continue
  s=json.loads(raw)
  if s.get('kind')=='group_formula' and s.get('reduction')=='mean_floor':
   x=s.get('expression',[])
   if x in (['a'],['a','100','mul'],['100','a','mul'],['a','10000','mul'],['10000','a','mul']):return True
  if s.get('kind')=='dataflow':
   p=s.get('program',{});x=p.get('expression')
   if p.get('fields')==['a'] and p.get('policy')=='observed' and isinstance(x,list):
    # Existing same proportion, expressed with floor/integer scaling, is a
    # possible duplicate; do not create a precision-only edition automatically.
    raw_expr=json.dumps(x,separators=(',',':'))
    if 'floor_div' in raw_expr and '["agg","sum",["const",1]]' in raw_expr and '["agg","sum",["field","a"]]' in raw_expr:return True
 return False

def recover(db):
 import titan_local_design as design
 design.ensure_attempt_tables(db)
 if not {'id','occupation','title','benefit','source_revision'}<={r[1] for r in db.execute('PRAGMA table_info(discovery_needs)')}:return 0
 if db.execute("SELECT 1 FROM ecc_design_reviews WHERE status='pending' AND (contract LIKE '%\"kind\":\"dataflow\"%' OR contract LIKE '%\"kind\":\"typed_ratio\"%') LIMIT 1").fetchone():return 0
 with db:init(db)
 spec={'kind':ratio.KIND,'program':ratio.synthesize()};raw=design.canonical_candidate(spec);identity=hashlib.sha256(raw.encode()).hexdigest()
 old_contract=db.execute('SELECT status FROM innovation_needs WHERE id=?',(identity,)).fetchone()
 if old_contract and old_contract[0] in ('fixture_failed','business_review_pending'):return 0
 if not old_contract and possible_duplicate(db,identity):return 0
 for key,source in sorted(source_rows().items()):
  job,title,benefit,rev,mapping=source
  row=db.execute('''SELECT n.occupation,n.title,n.benefit,n.source_revision,a.status,a.attempts,a.retry_after,a.design_revision FROM discovery_needs n LEFT JOIN local_design_attempts a ON a.need_id=n.id WHERE n.id=?
    AND NOT EXISTS(SELECT 1 FROM ecc_design_reviews r WHERE r.need_id=n.id AND (r.status IN ('pending','accept') OR r.contract LIKE '%"kind":"typed_ratio"%'))
    AND NOT EXISTS(SELECT 1 FROM discovery_contract_links l WHERE l.need_id=n.id) AND NOT EXISTS(SELECT 1 FROM ecc_typed_ratio_attempts e WHERE e.need_id=n.id)''',(key,)).fetchone()
  if row is None or row[:3]!=(job,title,benefit) or not isinstance(row[3],str) or not re.fullmatch(r'[0-9a-f]{64}',row[3]):continue
  context={'occupation':job,'title':title,'benefit':benefit,'role_mapping':mapping};digest=design.review_digest(raw,design.validate_role_mapping(spec,mapping));old,attempts,retry,revision=row[4:]
  with db:
   cursor=db.execute('INSERT OR IGNORE INTO ecc_typed_ratio_attempts VALUES(?,?,?,?,?,?,?,?)',(key,digest,rev,row[3],old or 'new',attempts or 0,retry or 0,revision or design.DESIGN_REVISION))
   if cursor.rowcount!=1:continue
   if not design.stage_review(db,key,spec,[],context,within_transaction=True):
    db.execute('DELETE FROM ecc_typed_ratio_attempts WHERE need_id=? AND proposal_sha256=?',(key,digest));continue
   if old is not None:db.execute('INSERT OR IGNORE INTO local_design_history VALUES(?,?,?,?,?)',(key,revision,old,attempts,retry))
   db.execute("INSERT INTO local_design_attempts(need_id,status,attempts,retry_after,design_revision) VALUES(?,'review_pending',?,0,?) ON CONFLICT(need_id) DO UPDATE SET status='review_pending',retry_after=0",(key,max(1,attempts or 0),design.DESIGN_REVISION))
  return 1
 return 0

def verified_source_contexts(db,key,spec):
 import titan_local_design as design
 import titan_typed_ratio_review as formal
 raw=design.canonical_candidate(spec);result=[]
 for need,digest,context,reviewer in db.execute('''SELECT l.need_id,r.proposal_sha256,r.context,r.reviewer_model FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id WHERE l.contract_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit' ''',(key,raw)):
  try:
   snap=json.loads(context)
   if reviewer==formal.VERSION and matches(db,need,digest,raw,snap) and formal.verified(db,need,digest,raw,snap):result.append(snap['occupation'])
  except (ValueError,TypeError,KeyError):continue
 return sorted(set(result))
