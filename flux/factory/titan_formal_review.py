"""Independent exact-source algebraic review for formal dataflow contracts.
This reviewer does not call the planner, source parser, synthesizer or numeric
compiler to prove the polynomial. It is intentionally unavailable for ambiguous
needs, arbitrarily supplied examples, or open-ended contracts. No commercial approval.
"""
import hashlib,json,re,unicodedata
VERSION='formal-source-algebra-v1'

def tokens(value):
 if not isinstance(value,str) or not 1<=len(value)<=500:raise ValueError('invalid requirement')
 # A separate tokenizer, not the proposal parser's full-match regular expressions.
 normalized=unicodedata.normalize('NFC',value.casefold()).replace('’',"'")
 return re.findall(r"[a-zàâçéèêëîïôùûüÿœ-]+|[^\s]",normalized)

def polynomial(node):
 """Independent exact integer polynomial interpretation. Monomials are sorted variables."""
 if not isinstance(node,(list,tuple)) or not node:raise ValueError('bad expression')
 op=node[0]
 if op=='field' and len(node)==2 and node[1] in ('a','b','c','d'):return {(node[1],):1}
 if op=='const' and len(node)==2 and type(node[1]) is int and node[1] in (0,1,100,10000):return {():node[1]} if node[1] else {}
 if op not in ('add','sub','mul') or len(node)!=3:raise ValueError('unproven operation')
 left,right=polynomial(node[1]),polynomial(node[2]);result={}
 if op=='mul':
  for a,x in left.items():
   for b,y in right.items():
    m=tuple(sorted(a+b));result[m]=result.get(m,0)+x*y
 else:
  result=dict(left)
  for m,v in right.items():result[m]=result.get(m,0)+(v if op=='add' else -v)
 return {m:v for m,v in result.items() if v}

def prove(raw,context):
 """Return a reproducible proof certificate, or fail closed before any intake."""
 if not isinstance(context,dict) or set(context)!={'occupation','title','benefit','role_mapping'}:raise ValueError('unverifiable context')
 x=json.loads(raw);p=x.get('program');mapping=context.get('role_mapping'); t=tokens(context['benefit']);
 if not isinstance(x,dict) or set(x)!={'kind','program'} or any(tok in ('fictif','fictive','fiction','simulé','simulée') for tok in tokens(context['title'])):raise ValueError('unproven source form')
 if t and t[-1]=='.':t.pop()
 if not isinstance(p,dict) or set(p)!={'schema','fields','policy','expression'} or x.get('kind')!='dataflow' or p['schema']!=1 or p['policy']!='observed':raise ValueError('unproven dataflow schema')
 # Formal grammar recognizes only two explicitly specified literal operations.
 # It uses word tokens and positional proof obligations independent of generation.
 if len(t)==8 and t[:3]==['additionne','les','seules'] and t[3] in ('pièces','fiches','lignes','références','notices','observations') and t[4:7]==['déclarées','traçables','par']:
  entity,group=t[3],t[7]
  if not re.fullmatch(r'[a-zàâçéèêëîïôùûüÿœ-]{2,30}',group):raise ValueError('unproven group')
  expected_fields=['a'];expected={("a",):1};expected_mapping={'input_roles':['nombre de '+entity+' déclarées'],'result_role':'total des '+entity+' déclarées traçables','group_role':group,'unit_role':entity,'trace_role':entity+' déclarées traçables'};theorem='sum_traceable_scalar'
 elif len(t)==15 and t[:7]==['calcule','la','somme','d',"'",'unités-kilomètres','par'] and t[8:]==['et','unité',',','uniquement','si','distance','tracée']:
  group=t[7]
  if not re.fullmatch(r'[a-zàâçéèêëîïôùûüÿœ-]{2,30}',group):raise ValueError('unproven group')
  expected_fields=['a','b'];expected={('a','b'):1};expected_mapping={'input_roles':['quantité en unité déclarée','distance en kilomètres'],'result_role':'total unités-kilomètres correspondant aux distances tracées','group_role':group,'unit_role':'unité déclarée','trace_role':'distance tracée'};theorem='sum_traceable_product'
 else:raise ValueError('source semantics outside formal grammar')
 # The aggregate form must be a true sum of a polynomial in the declared input
 # roles. The symbolic polynomial is proved by an independent implementation.
 expr=p['expression']
 if not isinstance(expr,list) or len(expr)!=3 or expr[:2]!=['agg','sum'] or p['fields']!=expected_fields or mapping!=expected_mapping:raise ValueError('unproven role, grouping, or aggregation')
 actual=polynomial(expr[2])
 if actual!=expected:raise ValueError('formal arithmetic mismatch')
 cert={'version':VERSION,'source_tokens':t,'source_row_sha256':hashlib.sha256(json.dumps([context['occupation'],context['title'],context['benefit']],ensure_ascii=False).encode()).hexdigest(),'contract_sha256':hashlib.sha256(raw.encode()).hexdigest(),'mapping_sha256':hashlib.sha256(json.dumps(mapping,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'theorem':theorem,'polynomial':[[list(k),v] for k,v in sorted(actual.items())],'aggregation':'sum','selection':'only explicit observed yes','partition':'exact group and unit','commercial_approval':False}
 return cert

def record(db,need,digest,raw,context):
 cert=prove(raw,context);body=json.dumps(cert,sort_keys=True,separators=(',',':'),ensure_ascii=False);checksum=hashlib.sha256(body.encode()).hexdigest()
 db.execute('CREATE TABLE IF NOT EXISTS ecc_formal_reviews(need_id TEXT NOT NULL,proposal_sha256 TEXT NOT NULL,version TEXT NOT NULL,proof_sha256 TEXT NOT NULL,certificate TEXT NOT NULL,PRIMARY KEY(need_id,proposal_sha256))')
 db.execute('INSERT OR IGNORE INTO ecc_formal_reviews VALUES(?,?,?,?,?)',(need,digest,VERSION,checksum,body))
 if not verified(db,need,digest,raw,context):raise ValueError('formal certificate mismatch')
 return cert

def verified(db,need,digest,raw,context):
 if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ecc_formal_reviews'").fetchone():return False
 row=db.execute('SELECT version,proof_sha256,certificate FROM ecc_formal_reviews WHERE need_id=? AND proposal_sha256=?',(need,digest)).fetchone()
 if row is None:return False
 try:
  cert=prove(raw,context);body=json.dumps(cert,sort_keys=True,separators=(',',':'),ensure_ascii=False)
  return row==(VERSION,hashlib.sha256(body.encode()).hexdigest(),body)
 except (ValueError,TypeError,KeyError):return False
