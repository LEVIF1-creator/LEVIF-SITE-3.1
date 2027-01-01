"""Strict literal comparison proposals from the exact published needs source.
This parser proposes arithmetic only. Independent review and technical proof remain mandatory.
"""
import hashlib,json,re
from pathlib import Path
OPS={'plus':'add','+':'add','moins':'sub','multiplié par':'mul','multipliée par':'mul','multipliés par':'mul','multipliées par':'mul'}
SPLIT_OP=re.compile(r'\s*(\+|\bplus\b|\bmoins\b|\bmultipli(?:é|ée|és|ées) par\b)\s*',re.I)
SEP=re.compile(r'\s+(?:à|au|aux|contre)\s+',re.I)
INVALID=re.compile(r'\b(?:ou|si|sauf|selon|lorsque|quand|sinon|avant|après|arrondi|plafonner|group(?:e|és)|par groupe|par catégorie|par canal|par devise|chaque|et|ficti(?:f|fs|ve|ves))\b',re.I)
def candidate(title,benefit):
 if not isinstance(title,str) or not isinstance(benefit,str) or not 1<=len(title)<=250 or not 1<=len(benefit)<=500:return None
 if re.search(r'\bficti(?:f|fs|ve|ves)\b',title+' '+benefit,re.I):return None
 text=' '.join(benefit.strip().rstrip('.').split()); text=re.sub(r'\s*,\s*',' ',text)
 m=re.fullmatch(r'Comparer (.+)',text,re.I)
 if m:
  parts=SEP.split(m.group(1));
  if len(parts)!=2:return None
 else:
  m=re.fullmatch(r'Calculer (.+?)\s*;\s*comparer\s+(?:à|au|aux|contre)\s+(.+)',text,re.I)
  if not m:return None
  parts=list(m.groups())
 if len(parts)!=2 or not all(parts):return None
 roles=[]
 def operand(label):
  label=label.strip()
  if not (2<=len(label)<=80 and re.fullmatch(r"[\w\s’'-]+",label,re.U)) or INVALID.search(label) or re.search(r'\d',label):raise ValueError('ambiguous role')
  if label.casefold() in ('a','b','c','d'):raise ValueError('nonsemantic role')
  previous=next((i for i,r in enumerate(roles) if r.casefold()==label.casefold()),None)
  if previous is not None:return [chr(97+previous)]
  if len(roles)>=4:raise ValueError('too many roles')
  roles.append(label);return [chr(96+len(roles))]
 def term(expr):
  split=SPLIT_OP.split(expr)
  if len(split)%2!=1 or any(not item for item in split):raise ValueError('ambiguous expression')
  # Multiplication binds before addition and subtraction, standard arithmetic.
  tokens=operand(split[0]); total=[]; pending=None
  for word,label in zip(split[1::2],split[2::2]):
   op=OPS[word.casefold()]; part=operand(label)
   if op=='mul':tokens+=part+[op]
   else:
    if not total:total=tokens
    else:total+=tokens+[pending]
    pending=op;tokens=part
  return total+tokens+[pending] if pending else tokens
 try:
  expr=term(parts[0])+term(parts[1])+['sub']
  if len(roles)<2 or len(expr)<5:return None
  spec={'kind':'formula','expression':expr}
  mapping={'input_roles':roles,'result_role':'écart signé : calcul de gauche moins calcul de droite'}
  return spec,mapping
 except (ValueError,KeyError):return None

# Source membership is checked from the actual installed public source bytes,
# not a caller-declared revision or a list of hard-coded occupations.
SOURCE=Path(__file__).resolve().parents[2]/"flux/metiers/systems.json"
MAX_SOURCE_BYTES=8*1024*1024
MAX_SOURCE_NEEDS=50000

def public_candidates():
    """Return exact immutable source rows for all strictly parsed full comparisons."""
    try:
        if not SOURCE.is_file() or SOURCE.is_symlink() or SOURCE.stat().st_size>MAX_SOURCE_BYTES:return {}
        with SOURCE.open('rb') as f:raw=f.read(MAX_SOURCE_BYTES+1)
        if len(raw)>MAX_SOURCE_BYTES:return {}
        source_revision=hashlib.sha256(raw).hexdigest();data=json.loads(raw)
        if not isinstance(data,dict):return {}
        rows={};count=0
        for job,items in data.items():
            if not isinstance(job,str) or not isinstance(items,list):return {}
            for item in items:
                count+=1
                if count>MAX_SOURCE_NEEDS:return {}
                if not isinstance(item,dict):return {}
                title=item.get('title');benefit=item.get('benefit')
                if not isinstance(title,str) or not isinstance(benefit,str):continue
                title=title.strip();benefit=benefit.strip();proposal=candidate(title,benefit)
                if proposal is None:continue
                key=hashlib.sha256(json.dumps([job,title,benefit],ensure_ascii=False).encode()).hexdigest()
                spec,mapping=proposal
                rows[key]=(job,title,benefit,source_revision,spec,mapping)
        return rows
    except (OSError,ValueError,TypeError,UnicodeError):return {}
