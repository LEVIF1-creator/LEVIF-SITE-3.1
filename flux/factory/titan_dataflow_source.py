"""Exact-source compositional design proposals, not automatic approvals.
Natural-language support starts with literal observed aggregates. Source semantics
are checked independently of the synthesized AST and reviewer response.
"""
import hashlib,json,re, random
from functools import lru_cache
from pathlib import Path
import titan_dataflow as flow
SOURCE=Path(__file__).resolve().parents[2]/'flux/metiers/systems.json'
MAX_SOURCE=8*1024*1024
NAME=r'[a-zàâçéèêëîïôùûüÿœ-]{2,30}'
SCALAR=re.compile(rf'Additionne les seules (pièces|fiches|lignes|références|notices|observations) déclarées traçables par ({NAME})\.?',re.I)
PRODUCT=re.compile(rf'Calcule la somme d[’\']unités-kilomètres par ({NAME}) et unité, uniquement si distance tracée\.?',re.I)
SLOT_INTERVAL=4

def semantic_requirement(title,benefit):
 if not isinstance(title,str) or not isinstance(benefit,str) or not 1<=len(title)<=250 or not 1<=len(benefit)<=500:return None
 if re.search(r'\b(?:ficti(?:f|fs|ve|ves)|ou|sauf|sinon|estimation|simul\w*|non traçable)\b',title+' '+benefit,re.I):return None
 t=' '.join(benefit.strip().split())
 match=SCALAR.fullmatch(t)
 if match:
  item,group=match.groups();return 'observed_sum',{'input_roles':['nombre de '+item.casefold()+' déclarées'],'result_role':'total des '+item.casefold()+' déclarées traçables','group_role':group.casefold(),'unit_role':item.casefold(),'trace_role':item.casefold()+' déclarées traçables'}
 match=PRODUCT.fullmatch(t)
 if match:
  return 'observed_product_sum',{'input_roles':['quantité en unité déclarée','distance en kilomètres'],'result_role':'total unités-kilomètres correspondant aux distances tracées','group_role':match.group(1).casefold(),'unit_role':'unité déclarée','trace_role':'distance tracée'}
 return None

def examples(kind,seed):
 """Independent task oracle: fixed meaning of an explicit source operation, not AST evaluation."""
 rng=random.Random(seed);fields=['a'] if kind=='observed_sum' else ['a','b'];rows=[];expected=[]
 for i in range(5):
  g='G'+str(i//2);unit='u1' if i%2 else 'u2';known=[];absent=0
  for j in range(2+rng.randrange(5)):
   ob=i!=4 and rng.randrange(4)>0;row={'group_id':g,'unit':unit,'record_id':str(i*10+j),'observed':ob}
   for f in fields:row[f]=rng.randrange(100) if ob or rng.randrange(2) else None
   rows.append(row)
   if ob:
    # The source states literal sum or product-and-sum over traced records.
    known.append(row['a'] if kind=='observed_sum' else row['a']*row['b'])
   else:absent+=1
  expected.append([g,unit,len(known),absent,sum(known) if known else None])
 return rows,sorted(expected,key=lambda x:(x[0],x[1]))

@lru_cache(maxsize=4)
def synthesize(kind):
 if kind not in ('observed_sum','observed_product_sum'):return None
 fields=['a'] if kind=='observed_sum' else ['a','b']
 train=[examples(kind,s) for s in (102,301,905,1201,9871)];valid=[examples(kind,s) for s in (202,401,1005,1301)];final=[examples(kind,s) for s in (712,911,1512,1988,2027,2211,3407,5555)]
 result=flow.search(fields,'observed',train,valid,max_nodes=12000,max_seconds=3)
 if result.get('status')!='candidate' or result.get('bounded'):return None
 program=flow.canonical_program(result['program'])
 if not all(flow.run(program,rows)==expected for rows,expected in final):return None
 if not all(flow.independent_oracle(program,rows)==expected for rows,expected in final):return None
 return program

def public_candidates():
 try:
  if not SOURCE.is_file() or SOURCE.is_symlink() or SOURCE.stat().st_size>MAX_SOURCE:return {}
  raw=SOURCE.read_bytes();rev=hashlib.sha256(raw).hexdigest();data=json.loads(raw);result={};total=0
  if not isinstance(data,dict):return {}
  for job,items in data.items():
   if not isinstance(job,str) or not isinstance(items,list):return {}
   for x in items:
    total+=1
    if total>50000 or not isinstance(x,dict):return {}
    t,b=x.get('title'),x.get('benefit')
    if not isinstance(t,str) or not isinstance(b,str):continue
    t,b=t.strip(),b.strip();req=semantic_requirement(t,b)
    if req is None:continue
    kind,mapping=req;program=synthesize(kind)
    if program is None:continue
    key=hashlib.sha256(json.dumps([job,t,b],ensure_ascii=False).encode()).hexdigest()
    result[key]=(job,t,b,rev,{'kind':'dataflow','program':program},mapping,kind)
  return result
 except (OSError,ValueError,TypeError,KeyError,UnicodeError):return {}

def init(db):
 db.execute('''CREATE TABLE IF NOT EXISTS ecc_dataflow_attempts(need_id TEXT PRIMARY KEY,proposal_sha256 TEXT NOT NULL,source_revision TEXT NOT NULL,original_source_revision TEXT NOT NULL,prior_status TEXT NOT NULL,prior_attempts INTEGER NOT NULL,prior_retry_after REAL NOT NULL,prior_local_revision INTEGER NOT NULL)''')
 db.execute('CREATE TABLE IF NOT EXISTS local_dataflow_schedule(singleton INTEGER PRIMARY KEY CHECK(singleton=1),slot INTEGER NOT NULL CHECK(slot BETWEEN 0 AND 3))')
 db.execute('INSERT OR IGNORE INTO local_dataflow_schedule VALUES(1,0)')

def marker_exists(db,key):
 return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ecc_dataflow_attempts'").fetchone() and db.execute('SELECT 1 FROM ecc_dataflow_attempts WHERE need_id=?',(key,)).fetchone())

def matches(db,key,digest,raw,context):
 import titan_local_design as design
 source=public_candidates().get(key)
 if source is None or not marker_exists(db,key):return False
 marker=db.execute('SELECT source_revision,original_source_revision FROM ecc_dataflow_attempts WHERE need_id=? AND proposal_sha256=?',(key,digest)).fetchone()
 if marker is None:return False
 job,title,benefit,rev,spec,mapping,kind=source;stored=db.execute('SELECT occupation,title,benefit,source_revision FROM discovery_needs WHERE id=?',(key,)).fetchone()
 expected={'occupation':job,'title':title,'benefit':benefit,'role_mapping':mapping}
 return bool(isinstance(marker[0],str) and re.fullmatch(r'[0-9a-f]{64}',marker[0]) and stored==(job,title,benefit,marker[1]) and context==expected and raw==design.canonical_candidate(spec) and digest==design.review_digest(raw,design.validate_role_mapping(spec,mapping)))

def recover(db):
 """Recover a literal source task through general synthesis, bounded to one review.
 A prior rejection of a different contract remains in history. New dataflow contracts require a new independent review; never reopen an rejected dataflow contract.
 """
 import titan_local_design as design
 design.ensure_attempt_tables(db)
 if not {'id','occupation','title','benefit','source_revision'}<={r[1] for r in db.execute('PRAGMA table_info(discovery_needs)')}:return 0
 if db.execute("SELECT 1 FROM ecc_design_reviews WHERE status='pending' AND contract LIKE '%\"kind\":\"dataflow\"%' LIMIT 1").fetchone():return 0
 with db:
  init(db);slot=db.execute('SELECT slot FROM local_dataflow_schedule WHERE singleton=1').fetchone()[0]
  db.execute('UPDATE local_dataflow_schedule SET slot=(slot+1)%? WHERE singleton=1',(SLOT_INTERVAL,))
 if slot!=0:return 0
 candidates=[]
 for key,source in public_candidates().items():
  job,title,benefit,rev,spec,mapping,kind=source
  row=db.execute('''SELECT n.occupation,n.title,n.benefit,n.source_revision,a.status,a.attempts,a.retry_after,a.design_revision FROM discovery_needs n LEFT JOIN local_design_attempts a ON a.need_id=n.id WHERE n.id=? AND (a.status IS NULL OR a.status IN ('no_fit','rejected')) AND NOT EXISTS(SELECT 1 FROM ecc_design_reviews r WHERE r.need_id=n.id AND (r.status IN ('pending','accept') OR r.contract LIKE '%"kind":"dataflow"%')) AND NOT EXISTS(SELECT 1 FROM discovery_contract_links l WHERE l.need_id=n.id) AND NOT EXISTS(SELECT 1 FROM ecc_dataflow_attempts e WHERE e.need_id=n.id)''',(key,)).fetchone()
  if row is None or row[:3]!=(job,title,benefit) or not isinstance(row[3],str) or not re.fullmatch(r'[0-9a-f]{64}',row[3]):continue
  raw=design.canonical_candidate(spec);contract=hashlib.sha256(raw.encode()).hexdigest()
  if db.execute('SELECT 1 FROM innovation_needs WHERE id=?',(contract,)).fetchone():continue
  candidates.append((row[4] is None,key,source,row,raw))
 for _,key,source,row,raw in sorted(candidates,key=lambda x:(x[0],x[1])):
  job,title,benefit,rev,spec,mapping,kind=source;context={'occupation':job,'title':title,'benefit':benefit,'role_mapping':mapping};digest=design.review_digest(raw,design.validate_role_mapping(spec,mapping));old,attempts,retry,revision=row[4:]
  with db:
   cursor=db.execute('INSERT OR IGNORE INTO ecc_dataflow_attempts VALUES(?,?,?,?,?,?,?,?)',(key,digest,rev,row[3],old or 'new',attempts or 0,retry or 0,revision or design.DESIGN_REVISION))
   if cursor.rowcount!=1:continue
   if not design.stage_review(db,key,spec,[],context,within_transaction=True):
    db.execute('DELETE FROM ecc_dataflow_attempts WHERE need_id=? AND proposal_sha256=?',(key,digest));continue
   if old is not None:db.execute('INSERT OR IGNORE INTO local_design_history VALUES(?,?,?,?,?)',(key,revision,old,attempts,retry))
   db.execute("INSERT INTO local_design_attempts(need_id,status,attempts,retry_after,design_revision) VALUES(?,'review_pending',?,0,?) ON CONFLICT(need_id) DO UPDATE SET status='review_pending',retry_after=0",(key,max(1,attempts or 0),design.DESIGN_REVISION))
  return 1
 return 0

def verified_source_contexts(db,key,spec):
 """Link must retain a real matching source snapshot and affirmative ECC verdict."""
 import titan_local_design as design
 raw=design.canonical_candidate(spec)
 import titan_formal_review as formal
 result=[]
 for need,digest,context,reviewer in db.execute('''SELECT l.need_id,r.proposal_sha256,r.context,r.reviewer_model FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id WHERE l.contract_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit' ''',(key,raw)):
  try:
   snapshot=json.loads(context)
   if reviewer==formal.VERSION and matches(db,need,digest,raw,snapshot) and formal.verified(db,need,digest,raw,snapshot):result.append(snapshot["occupation"])
  except (ValueError,TypeError,KeyError):continue
 return sorted(set(result))

def approved_source(db,key,spec):
 return bool(verified_source_contexts(db,key,spec))
