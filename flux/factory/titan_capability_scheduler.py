"""Autonomous bounded exploration of the certified capability library.
Need identities, not hand-picked product paths, determine the exploration window.
New verified handles can revisit a prior numeric no-fit without a code revision.
No free-form code, extra model call, duplicate acceptance or query at unbounded size.
"""
import hashlib,json,time

WINDOW=24;SCAN=8;MENU=3

def init(db):
 db.execute('CREATE TABLE IF NOT EXISTS capability_menu_observations(need_id TEXT PRIMARY KEY,observed_at REAL NOT NULL)')
 db.execute('CREATE TABLE IF NOT EXISTS capability_menu_offers(need_id TEXT NOT NULL,contract_id TEXT NOT NULL,PRIMARY KEY(need_id,contract_id))')
 db.execute('CREATE TABLE IF NOT EXISTS capability_menu_cursor(singleton INTEGER PRIMARY KEY CHECK(singleton=1),last_need TEXT NOT NULL)')

def record(db,need_id,memory):
 """Record only an actual, completed planner response, in its attempt transaction."""
 init(db)
 ids={x['contract_id'] for x in memory.get('certified_calculations_same_occupation',[])+memory.get('certified_transferable_arithmetic',[])}
 if len(ids)>MENU:raise ValueError('invalid offered menu')
 db.execute('INSERT OR REPLACE INTO capability_menu_observations VALUES(?,?)',(need_id,time.time()))
 db.executemany('INSERT OR IGNORE INTO capability_menu_offers VALUES(?,?)',((need_id,k) for k in sorted(ids)))

def offered_before(db,need,key):
 return bool(db.execute('SELECT 1 FROM capability_menu_offers WHERE need_id=? AND contract_id=?',(need,key)).fetchone())

def candidates(db,need,occupation,same,unseen,limit,verify,exclude=()):
 """Bounded indexed range scan around a deterministic need-derived pivot.
 Two windows at most; no LIMIT on the original first 24 IDs forever.
 """
 if not 0<limit<=MENU:return []
 init(db);pivot=hashlib.sha256(str(need).encode()).hexdigest()
 columns={r[1] for r in db.execute('PRAGMA table_info(discovery_needs)')}
 if same and (not occupation or 'occupation' not in columns):return []
 base='''SELECT DISTINCT i.id,i.contract FROM innovation_needs i JOIN capability_reviews r ON r.id=i.id
 WHERE i.status='design_approved' AND i.contract LIKE '%"kind":"formula"%' '''
 params=[]
 if same:
  base+=' AND EXISTS(SELECT 1 FROM discovery_contract_links l JOIN discovery_needs n ON n.id=l.need_id WHERE l.contract_id=i.id AND n.occupation=?)';params.append(occupation)
 base+=(' AND NOT EXISTS' if unseen else ' AND EXISTS')+'(SELECT 1 FROM capability_menu_offers o WHERE o.need_id=? AND o.contract_id=i.id)';params.append(need)
 checked=0;found=[];excluded=set(exclude)
 for op in ('>=','<'):
  if len(found)>=limit or checked>=WINDOW:break
  rows=db.execute(base+f' AND i.id {op} ? ORDER BY i.id LIMIT ?',(*params,pivot,WINDOW-checked)).fetchall()
  for key,raw in rows:
   checked+=1
   if key in excluded:continue
   try:spec=json.loads(raw);ok=spec.get('kind')=='formula' and verify(db,key,spec)
   except (ValueError,TypeError,KeyError):ok=False
   if not ok:continue
   found.append({'expression':spec['expression'],'contract_id':key})
   if len(found)>=limit:break
 return found

def menu(db,need,occupation,allow_transfer,verify):
 same=[];global_items=[];seen=set()
 # Reuse actual matching profession first, then explore new certified arithmetic
 # from other professions before repeating known handles. The reviewer must
 # still prove role mapping and the compiled result must be qualified anew.
 for unseen in (True,False):
  for local,destination in ((True,same),(False,global_items)):
   if not local and not (allow_transfer and occupation):continue
   remaining=MENU-len(seen)
   if remaining<=0:break
   rows=candidates(db,need,occupation,local,unseen,remaining,verify,seen)
   for item in rows:destination.append(item);seen.add(item['contract_id'])
  if len(seen)>=MENU:break
 for idx,item in enumerate(same+global_items,1):item['handle']='c'+str(idx)
 return same,global_items

def dynamic_candidate(db,concrete,official_exclusion,revision,kinds_for,memory_for):
 """At most one eligible revisited no-fit in the existing transfer slot.
 Prior no-fit, no prior link, fewer than three attempts, actual new certified
 arithmetic not previously offered. Persist a scan cursor for stale/irrelevant
 rows. No grammar revision bump or reset of earlier refusals is needed.
 """
 init(db)
 last=db.execute('SELECT last_need FROM capability_menu_cursor WHERE singleton=1').fetchone();last=last[0] if last else ''
 q=f'''SELECT n.id,n.title,n.benefit,a.status,n.occupation
 FROM local_design_attempts a JOIN discovery_needs n ON n.id=a.need_id
 JOIN capability_menu_observations m ON m.need_id=n.id
 JOIN local_design_gaps g ON g.need_id=n.id AND g.design_revision=a.design_revision
 WHERE a.status='no_fit' AND g.gap='numeric_operation' AND a.design_revision=? AND a.attempts<3 AND a.retry_after<=?
 AND ({concrete}=1 OR flux_operational_priority(n.id)=0 OR flux_explicit_fiction(n.title,n.benefit)=0)
 {official_exclusion}
 AND NOT EXISTS(SELECT 1 FROM discovery_contract_links l JOIN innovation_needs i ON i.id=l.contract_id WHERE l.need_id=n.id AND i.status IN ('design_approved','review_required','fixture_passed'))
 AND NOT EXISTS(SELECT 1 FROM ecc_design_reviews r WHERE r.need_id=n.id AND r.status='pending')
 AND EXISTS(SELECT 1 FROM innovation_needs i JOIN capability_reviews r ON i.id=r.id WHERE i.status='design_approved' AND i.contract LIKE '%"kind":"formula"%' AND NOT EXISTS(SELECT 1 FROM capability_menu_offers o WHERE o.need_id=n.id AND o.contract_id=i.id))
 AND n.id > ? ORDER BY n.id LIMIT ?'''
 now=int(time.time());rows=db.execute(q,(revision,now,last,SCAN)).fetchall()
 if not rows and last:rows=db.execute(q,(revision,now,'',SCAN)).fetchall()
 for key,title,benefit,status,occupation in rows:
  kinds=kinds_for(title,benefit)
  if not kinds.intersection({'compose','group'}):continue
  m=memory_for(db,key,occupation,allow_transfer=True)
  offered=m.get('certified_calculations_same_occupation',[])+m.get('certified_transferable_arithmetic',[])
  if not any(not offered_before(db,key,x['contract_id']) for x in offered):continue
  if 'group' not in kinds and len(offered)<2:continue
  return key,title,benefit,status,occupation
 if rows:
  with db:db.execute('INSERT OR REPLACE INTO capability_menu_cursor VALUES(1,?)',(rows[-1][0],))
 return None
