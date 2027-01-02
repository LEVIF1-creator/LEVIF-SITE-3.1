"""TITAN compositional candidate algebra: no model-supplied executable code.
Bounded program synthesis from independent examples, technical proof only.
"""
from collections import defaultdict
from itertools import combinations,product
import hashlib,json,operator,re,time

OPS=('add','sub','mul','floor_div','min','max')
COMMUTATIVE={'add','mul','min','max'}
REDUCE=('sum','min','max','mean_floor')
CONSTANTS=(0,1,100,10000)
IDENT=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}')
MAX_INT=10**9;MAX_RESULT=10**36
MAX_ROWS=100000;MAX_GROUPS=1000

class Invalid(ValueError):pass

def calc(op,a,b):
 if a is None or b is None:return None
 if op=='floor_div' and b==0:return None
 value={'add':operator.add,'sub':operator.sub,'mul':operator.mul,'floor_div':operator.floordiv,'min':min,'max':max}[op](a,b)
 if abs(value)>MAX_RESULT:raise Invalid('arithmetic bound')
 return value

def canonical(node):
 if isinstance(node,list):node=tuple(node)
 if not isinstance(node,tuple) or not node:raise Invalid('bad node')
 op=node[0]
 if op=='field' and len(node)==2 and isinstance(node[1],str):return node
 if op=='const' and len(node)==2 and type(node[1]) is int and node[1] in CONSTANTS:return node
 if op=='agg' and len(node)==3 and node[1] in REDUCE:return ('agg',node[1],canonical(node[2]))
 if op in OPS and len(node)==3:
  a,b=canonical(node[1]),canonical(node[2]);return (op,*sorted((a,b),key=repr)) if op in COMMUTATIVE else (op,a,b)
 raise Invalid('unknown operation')

def complexity(node):
 return 1 if node[0] in ('field','const') else 1+complexity(node[2]) if node[0]=='agg' else 1+complexity(node[1])+complexity(node[2])

def validate_program(program):
 if not isinstance(program,dict) or set(program)!={'schema','fields','policy','expression'} or program['schema']!=1:raise Invalid('bad contract')
 fields=program['fields'];policy=program['policy'];
 if not isinstance(fields,list) or not 1<=len(fields)<=4 or fields!=list('abcd'[:len(fields)]) or policy not in ('all','observed'):raise Invalid('invalid field contract')
 node=canonical(program['expression'])
 if complexity(node)>25:raise Invalid('program too complex')
 def row(n):
  if n[0]=='field':
   if n[1] not in fields:raise Invalid('undeclared field')
   return
  if n[0]=='const':return
  if n[0] not in OPS:raise Invalid('nested aggregate')
  row(n[1]);row(n[2])
 def group(n):
  if n[0]=='agg':row(n[2]);return
  if n[0]=='const':return
  if n[0] not in OPS:raise Invalid('unaggregated field')
  group(n[1]);group(n[2])
 group(node);return node

def row_value(n,r):
 if n[0]=='field':return r[n[1]]
 if n[0]=='const':return n[1]
 return calc(n[0],row_value(n[1],r),row_value(n[2],r))

def group_value(n,rows):
 if n[0]=='const':return n[1]
 if n[0]=='agg':
  if not rows:return None
  values=[row_value(n[2],x) for x in rows]
  if any(v is None for v in values):return None
  return {'sum':lambda:sum(values),'min':lambda:min(values),'max':lambda:max(values),'mean_floor':lambda:sum(values)//len(values)}[n[1]]()
 return calc(n[0],group_value(n[1],rows),group_value(n[2],rows))

def prepare(fields,policy,rows):
 groups={};seen=set();keys={'group_id','unit','record_id','observed',*fields}
 for i,r in enumerate(rows):
  if i>=MAX_ROWS or set(r)!=keys:raise Invalid('row bound or invalid columns')
  g,u,rid=r['group_id'],r['unit'],r['record_id']
  if any(not isinstance(x,str) or not IDENT.fullmatch(x) for x in (g,u,rid)):raise Invalid('invalid identity')
  if r['observed'] not in (True,False) or type(r['observed']) is not bool:raise Invalid('trace must be boolean')
  if (g,u,rid) in seen:raise Invalid('duplicate row')
  seen.add((g,u,rid));key=(g,u)
  if key not in groups:
   if len(groups)>=MAX_GROUPS:raise Invalid('group bound')
   groups[key]=[[],0]
  included=policy=='all' or r['observed']
  for f in fields:
   v=r[f]
   if v is None and not included:continue
   if type(v) is not int or not 0<=v<=MAX_INT:raise Invalid('invalid or unknown numerical input')
  if included:groups[key][0].append({f:r[f] for f in fields})
  else:groups[key][1]+=1
 return [(g,u,vals,unknown) for (g,u),(vals,unknown) in sorted(groups.items())]

def run(program,rows):
 node=validate_program(program);out=[]
 for g,u,vals,unknown in prepare(program['fields'],program['policy'],rows):
  value=None if not vals else group_value(node,vals)
  if value is not None and abs(value)>MAX_RESULT:raise Invalid('result bound')
  out.append([g,u,len(vals),unknown,value])
 return out

def signature(program,probes):
 vals=[run(program,p) for p in probes]
 return hashlib.sha256(json.dumps(vals,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

def search(fields,policy,train,holdout,max_nodes=50000,max_seconds=8):
 """Generate bounded candidate programs from reusable operations, not a workflow library.
 train/holdout contain (input_rows, independently supplied expected full output).
 Search evaluates training only; holdout is used once for qualification of candidates.
 """
 if not train or not holdout:raise Invalid('independent held-out examples required')
 start=time.monotonic();tests=[];target=[];hold=[];htarget=[]
 for fixtures,dst,y in [(train,tests,target),(holdout,hold,htarget)]:
  for inp,expected in fixtures:
   prep=prepare(fields,policy,inp);shape=[[g,u,len(r),missing] for g,u,r,missing in prep]
   if [x[:4] for x in expected]!=shape:raise Invalid('oracle output coverage mismatch')
   dst.extend(r for _,_,r,_ in prep);y.extend(x[4] for x in expected)
 if len(tests)>200 or len(hold)>200:raise Invalid('example bound')
 # Candidate expressions are ranked by the size of their algebraic syntax tree.
 scalars=[('field',x) for x in fields]+[('const',x) for x in (0,1)]
 row_nodes=set(scalars)
 for a,b in product(scalars,repeat=2):
  if a[0]==b[0]=='const':continue
  for op in OPS:
   try:row_nodes.add(canonical((op,a,b)))
   except Invalid:pass
 basis=[];seen={};matches=[];examined=0;timed=False
 def vector(node,groups):return tuple(None if not g else group_value(node,g) for g in groups)
 def admit(node,v):
  nonlocal examined,timed
  examined+=1
  if examined>max_nodes or time.monotonic()-start>max_seconds:timed=True;return False
  if v==tuple(target):matches.append(node)
  # This is search-space pruning on training data, not a claim of global equivalence.
  if v not in seen:seen[v]=node;basis.append((node,v));return True
  return False
 def finalize():
  unique={canonical(n) for n in matches};qualified=[]
  for node in sorted(unique,key=lambda x:(complexity(x),repr(x))):
   try:
    if vector(node,hold)==tuple(htarget):qualified.append(node)
   except Invalid:pass
  if not qualified:return None
  best=qualified[0];program={'schema':1,'fields':fields,'policy':policy,'expression':best};validate_program(program)
  return {'status':'candidate','program':program,'examined':examined,'bounded':timed,'training_matches':len(unique),'validation_pass':len(qualified),'seconds':round(time.monotonic()-start,3),'minimal_alternatives':sum(complexity(x)==complexity(best) for x in qualified)}
 # Basic aggregates: one row expression + one reduction.
 for n in sorted(row_nodes,key=lambda x:(complexity(x),repr(x))):
  for reduction in REDUCE:
   node=('agg',reduction,n)
   try:v=vector(node,tests)
   except Invalid:continue
   admit(node,v)
   if timed:break
  if timed:break
 first_result=finalize()
 if first_result:return first_result
 # One more generic row-level algebra composition. Do not hard-code a three-
 # role business function: combine every valid two-role expression with a new
 # declared field, under the same bounded evaluation budget.
 if len(fields)>=3:
  extended=set()
  for n in row_nodes:
   if n[0] not in OPS:continue
   for f in fields:
    leaf=('field',f)
    if ('field',f) in (n[1],n[2]):continue
    for op in OPS:
     extended.add(canonical((op,n,leaf)));extended.add(canonical((op,leaf,n)))
  for n in sorted(extended,key=lambda x:(complexity(x),repr(x))):
   if timed:break
   for reduction in REDUCE:
    if timed:break
    node=('agg',reduction,n)
    try:v=vector(node,tests)
    except Invalid:continue
    admit(node,v)
  extended_result=finalize()
  if extended_result:return extended_result
 for k in CONSTANTS:admit(('const',k),tuple(None if not x else k for x in tests))
 first=list(basis)
 scaled=[]
 for n,v in first:
  if n[0]=='const':continue
  for k in (100,10000):
   node=canonical(('mul',n,('const',k)))
   try:z=tuple(calc('mul',x,k) if x is not None else None for x in v)
   except Invalid:continue
   if admit(node,z):scaled.append((node,z))
   if timed:break
  if timed:break
 # Search one generic scaled division composition before wider algebra.
 # This allows exact integer ratios of grouped measures, not average ratios.
 for a,va in scaled:
  if timed:break
  for b,vb in first:
   if timed:break
   try:z=tuple(calc('floor_div',x,y) for x,y in zip(va,vb))
   except Invalid:continue
   admit(canonical(('floor_div',a,b)),z)
 ratio_result=finalize()
 if ratio_result:return ratio_result
 # Bounded order of all group-level binary compositions.
 pool=sorted(first+scaled,key=lambda x:(complexity(x[0]),repr(x[0])))
 for ia,(a,va) in enumerate(pool):
  if timed:break
  for ib,(b,vb) in enumerate(pool):
   if timed:break
   for op in OPS:
    if op in COMMUTATIVE and ib<ia:continue
    if a[0]==b[0]=='const':continue
    node=canonical((op,a,b))
    if complexity(node)>25:continue
    try:z=tuple(calc(op,x,y) for x,y in zip(va,vb))
    except Invalid:continue
    admit(node,z)
    if timed:break
  if matches:
   result=finalize()
   if result:return result
 return {'status':'no_fit','examined':examined,'bounded':timed,'training_matches':len(set(matches)),'validation_pass':0,'seconds':round(time.monotonic()-start,3)}

# Trusted native compiler and independent differential verifier. The runtime below
# is bundled into the generated Python app; only validated data ASTs vary.
DATAFLOW_VALIDATOR='dataflow-v1-differential-observed-groups'
DATAFLOW_COLUMNS='group_id,unit,observed_count,unobserved_count,result'

def canonical_program(program):
 node=validate_program(program)
 return {'schema':1,'fields':list(program['fields']),'policy':program['policy'],'expression':json.loads(json.dumps(node,separators=(',',':')))}

def independent_oracle(program,rows):
 """Independent execution strategy: no run(), prepare(), group_value() or calc()."""
 from fractions import Fraction
 import math
 p=canonical_program(program);expression=p['expression'];sets=defaultdict(list);unknown=defaultdict(int)
 for r in rows:
  key=(r['group_id'],r['unit'])
  if p['policy']=='observed' and not r['observed']:unknown[key]+=1
  else:sets[key].append(r)
 def mathematical(n,rr=None,group=None):
  name=n[0]
  if name=='const':return Fraction(n[1])
  if name=='field':return Fraction(rr[n[1]])
  if name=='agg':
   if not group:return None
   values=[mathematical(n[2],rr=x) for x in group]
   if any(x is None for x in values):return None
   if n[1]=='sum':return sum(values,Fraction(0))
   if n[1]=='min':return min(values)
   if n[1]=='max':return max(values)
   if n[1]=='mean_floor':return Fraction(math.floor(sum(values,Fraction(0))/len(values)))
   raise Invalid('oracle aggregate')
  a,b=mathematical(n[1],rr,group),mathematical(n[2],rr,group)
  if a is None or b is None:return None
  if name=='add':return a+b
  if name=='sub':return a-b
  if name=='mul':return a*b
  if name=='floor_div':return None if b==0 else Fraction(math.floor(a/b))
  if name=='min':return min(a,b)
  if name=='max':return max(a,b)
  raise Invalid('oracle op')
 out=[]
 for g,u in sorted(set(sets)|set(unknown)):
  group=sets[g,u];v=mathematical(expression,group=group) if group else None
  out.append([g,u,len(group),unknown[g,u],int(v) if v is not None else None])
 return out

def corpus(program,seed=48371,groups=128):
 import random
 p=canonical_program(program);rng=random.Random(seed);rows=[]
 for i in range(groups):
  unit='u1' if i%2 else 'u2'; group='G'+str(i//2)
  for j in range(1+i%5):
   observed=(i%11!=0 and (j%3!=0 or i%3==0)) or p['policy']=='all'
   row={'group_id':group,'unit':unit,'record_id':str(i*10+j),'observed':observed}
   for f in p['fields']:
    row[f]=(rng.choice((0,1,7,23,100,10000,10**9)) if i%7==0 else rng.randrange(0,10000)) if observed or rng.randrange(2) else None
   rows.append(row)
 return rows

def csv_payload(program,rows):
 import csv,io
 cols=['group_id','unit','record_id','observed',*program['fields']]
 f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=cols,lineterminator='\n');w.writeheader()
 for r in rows:w.writerow({**r,'observed':'yes' if r['observed'] is True else 'no' if r['observed'] is False else r['observed']})
 return f.getvalue()

def compile_dataflow(spec):
 if set(spec)-{'kind','program'} or spec.get('kind','dataflow')!='dataflow':raise Invalid('unexpected dataflow fields')
 program=canonical_program(spec['program']);fields=program['fields'];header=','.join(['group_id','unit','record_id','observed',*fields]);rows=corpus(program,seed=24581,groups=8);fixture=csv_payload(program,rows).split('\n',1)[1]
 expected=[['' if v is None else str(v) for v in x] for x in independent_oracle(program,rows)]
 # Read the trusted runtime only; no source code is accepted from a need or model.
 from pathlib import Path
 runtime=Path(__file__).read_text(encoding='utf8').split('\ndef search(',1)[0]
 body=runtime+'\nprogram='+repr(program)+'\nparsed=[]\nfor r in rows:\n    expected_keys={"group_id","unit","record_id","observed",*program["fields"]}\n    if set(r)!=expected_keys or any(not isinstance(v,str) or len(v)>64 for v in r.values()):raise Invalid("bad dataflow row")\n    if r["observed"] not in ("yes","no"):raise Invalid("bad observed status")\n    row=dict(r);row["observed"]=r["observed"]=="yes"\n    for field in program["fields"]:\n        value=r[field]\n        if value=="":row[field]=None\n        elif re.fullmatch(r"0|[1-9][0-9]{0,9}",value):row[field]=int(value)\n        else:raise Invalid("invalid numeric cell")\n    parsed.append(row)\nout.extend(run(program,parsed))\n'
 return header,DATAFLOW_COLUMNS,fixture,expected,body

def verify_dataflow(spec,definition):
 import csv,subprocess,sys,tempfile
 from pathlib import Path
 from build_utilities import source
 from titan_unique import digest_source
 p=canonical_program(spec['program']);rows=corpus(p);expected=independent_oracle(p,rows)
 expected_csv=[['' if v is None else str(v) for v in a] for a in expected]
 header,columns,fixture,_,body=definition
 with tempfile.TemporaryDirectory() as d:
  d=Path(d);app=d/'app.py';app.write_text(source(header,columns,body),encoding='utf8');inp=d/'in.csv';output=d/'out.csv';inp.write_text(csv_payload(p,rows),encoding='utf8')
  res=subprocess.run([sys.executable,'-I',str(app),str(inp),str(output)],capture_output=True,timeout=25)
  if res.returncode:raise Invalid('independent execution failed')
  with output.open(encoding='utf8',newline='') as f:actual=list(csv.reader(f))
  if actual[0]!=columns.split(',') or actual[1:]!=expected_csv:raise Invalid('independent result mismatch')
  for i,invalid in enumerate([rows+[rows[0]], [dict(rows[0],unit='=bad')], [dict(rows[0],observed='uncertain')], [dict(rows[0],observed=True,**{p['fields'][0]:None})]]):
   a=d/f'invalid-{i}.csv';b=d/f'invalid-out-{i}.csv';a.write_text(csv_payload(p,invalid),encoding='utf8');r=subprocess.run([sys.executable,'-I',str(app),str(a),str(b)],capture_output=True,timeout=25)
   if r.returncode==0 or b.exists():raise Invalid('invalid input accepted')
 # Shared corpus and policy/schema bind fingerprint; source titles/labels never do.
 fingerprint=hashlib.sha256(json.dumps([p['fields'],p['policy'],expected],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
 return {'validator':DATAFLOW_VALIDATOR,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':len(expected),'valid_cases':len(expected)}
