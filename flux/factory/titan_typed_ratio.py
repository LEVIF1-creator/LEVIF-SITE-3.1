"""Typed compositional rational dataflow: exact observed binary proportions.
A reusable functional contract, not one program per profession. No decision or
external action follows a result. Independent examples and exact source proof
are required before ordinary queue manufacturing.
"""
import csv,hashlib,io,json,random,subprocess,sys,tempfile
from pathlib import Path
from fractions import Fraction
from functools import lru_cache
import titan_rational_algebra as algebra
import titan_dataflow as df
KIND='typed_ratio';VALIDATOR='typed-rational-binary-v1';HEADER='group_id,unit,record_id,observed,a';COLUMNS='group_id,unit,observed_count,unobserved_count,result_numerator,result_denominator'
TITLE='Mesure exacte de proportion de statuts déclarés par groupe'
DESCRIPTION='Compte les observations connues et inconnues par groupe et unité, puis calcule la fraction exacte des statuts déclarés correspondants. Aucune classification ni décision automatique.'
GUIDE=(TITLE,"Fournir group_id (groupe déclaré, créneau daté, zone ou portefeuille), unit identique par périmètre, record_id distinct. observed=yes si statut connu et no sinon ; a=1 si le statut cible est explicitement déclaré, 0 sinon, vide uniquement si observed=no. Le moteur compte connu et inconnu, puis restitue le numérateur et dénominateur réduits de la proportion constatée ; aucun connu donne deux cellules vides. Ne mélange pas les unités ni n'invente un statut. Aucune décision ou action automatique. Utiliser un fichier de résultat nouveau.")

@lru_cache(maxsize=1)
def expected_algebra():
    return algebra.canonical_program({'schema':2,'fields':['a'],'policy':'observed','numerator':['agg','sum',['field','a']],'denominator':['agg','sum',['const',1]]})
def canonical_program(program):
    if not isinstance(program,dict) or set(program)!={'schema','algebra','domains'} or program['schema']!=1 or program['domains']!={'a':'binary_declared'}:raise ValueError('unsupported typed contract')
    p=algebra.canonical_program(program['algebra'])
    if p!=expected_algebra():raise ValueError('typed ratio outside reviewed compiler scope')
    return {'schema':1,'algebra':p,'domains':{'a':'binary_declared'}}
def public_metadata_contracts():
    """The trusted compiler declares copy by its canonical functional contract.
    Publication never relies on the title or occupation to identify a product.
    """
    return [({'kind':KIND,'program':canonical_program({'schema':1,'algebra':expected_algebra(),'domains':{'a':'binary_declared'}})},TITLE,DESCRIPTION)]

def examples(seed,groups):
    """Independent task oracle: count explicit states and reduce ratio exactly."""
    rng=random.Random(seed);rows=[];expected=[]
    for i in range(groups):
        g='G'+str(i//2);unit='u1' if i%2 else 'u2';bits=[];unknown=0
        for j in range(1+i%12):
            observed=i%11!=0 and (j%3!=0 or i%3==0);v=0 if i%13==0 else 1 if i%17==0 else rng.randrange(2)
            if observed:bits.append(v)
            else:unknown+=1
            rows.append({'group_id':g,'unit':unit,'record_id':str(j),'observed':observed,'a':v if observed else None})
        fraction=Fraction(sum(bits),len(bits)) if bits else None
        expected.append([g,unit,len(bits),unknown,fraction.numerator if fraction is not None else None,fraction.denominator if fraction is not None else None])
    return rows,sorted(expected,key=lambda x:(x[0],x[1]))
@lru_cache(maxsize=1)
def synthesize():
    s=algebra.synthesize(['a'],'observed',[examples(x,15) for x in (11,23,37)],[examples(x,25) for x in (41,67)])
    if s.get('status')!='candidate':raise ValueError('typed synthesis failed')
    p=canonical_program({'schema':1,'algebra':s['program'],'domains':{'a':'binary_declared'}})
    if not all(run(p,rows)==result and algebra.oracle(p['algebra'],rows)==result for rows,result in [examples(seed,128) for seed in (101,173)]):raise ValueError('typed held-out proof failed')
    return p

def run(contract,rows):
    p=canonical_program(contract)
    if any((x.get('observed') is True or x.get('a') is not None) and (type(x.get('a')) is not int or x['a'] not in (0,1)) for x in rows):raise df.Invalid('binary status must be known, 0 or 1')
    return algebra.run(p['algebra'],rows)

def compile_typed_ratio(spec):
    if set(spec)-{'kind','program'} or spec.get('kind',KIND)!=KIND:raise ValueError('unexpected typed ratio fields')
    p=canonical_program(spec['program']);program=p['algebra'];rows,expected=examples(1231,8)
    fixture=df.csv_payload(program,rows).split('\n',1)[1]
    result=[['' if v is None else str(v) for v in x] for x in expected]
    # Copy the trusted existing algebra runtime without changing its old file or
    # archive identities. The new ratio compiler uses only canonical data ASTs.
    raw=Path(df.__file__).read_text(encoding='utf8');runtime=raw.split('\ndef search(',1)[0]
    scalar=raw.split('\ndef canonical_program(program):',1)[1].split('\ndef independent_oracle',1)[0]
    runtime+='\ndef canonical_program(program):'+scalar
    runtime+='\nfrom types import SimpleNamespace\nimport math\ndf=SimpleNamespace(Invalid=Invalid,canonical_program=canonical_program,canonical=canonical,complexity=complexity,prepare=prepare,group_value=group_value,MAX_RESULT=MAX_RESULT)\n'
    core=Path(algebra.__file__).read_text(encoding='utf8').split('import titan_dataflow as df',1)[1].split('\ndef oracle(',1)[0]
    body=runtime+core+'\nprogram='+repr(program)+'''\nparsed=[]
for r in rows:
    if set(r)!={'group_id','unit','record_id','observed','a'} or any(not isinstance(v,str) or len(v)>64 for v in r.values()):raise Invalid('bad typed row')
    if r['observed'] not in ('yes','no'):raise Invalid('bad observed flag')
    x=dict(r);x['observed']=r['observed']=='yes'
    if r['a']=='':x['a']=None
    elif r['a'] in ('0','1'):x['a']=int(r['a'])
    else:raise Invalid('binary status must be 0 or 1')
    if x['observed'] and x['a'] is None:raise Invalid('observed status missing')
    parsed.append(x)
out.extend(run(program,parsed))
'''
    return HEADER,COLUMNS,fixture,result,body

def verify_typed_ratio(spec,definition):
    from build_utilities import source
    from titan_unique import digest_source
    p=canonical_program(spec['program']);groups=128;rows,expected=examples(829,groups)
    if run(p,rows)!=expected or algebra.oracle(p['algebra'],rows)!=expected:raise ValueError('independent typed result mismatch')
    header,columns,fixture,_,body=definition
    with tempfile.TemporaryDirectory() as name:
        d=Path(name);app=d/'app.py';app.write_text(source(header,columns,body),encoding='utf8');src=d/'in.csv';dst=d/'out.csv';src.write_text(df.csv_payload(p['algebra'],rows),encoding='utf8')
        cmd=[sys.executable,'-I',str(app),str(src),str(dst)];r=subprocess.run(cmd,capture_output=True,timeout=25)
        if r.returncode:raise ValueError('independent execution failed')
        with dst.open(encoding='utf8',newline='') as f:actual=list(csv.reader(f))
        if actual!=[columns.split(',')]+[['' if v is None else str(v) for v in x] for x in expected]:raise ValueError('independent result mismatch')
        first=dict(rows[0],observed=True,a=1)
        for k,bad in enumerate(([dict(first,a=2)],[dict(first,a=None)],[dict(first,a=-1)],[first,first],[dict(first,unit='=bad')],[dict(first,observed='uncertain')])):
            a=d/f'invalid-{k}.csv';b=d/f'invalid-out-{k}.csv';a.write_text(df.csv_payload(p['algebra'],bad),encoding='utf8');res=subprocess.run([sys.executable,'-I',str(app),str(a),str(b)],capture_output=True,timeout=25)
            if res.returncode==0 or b.exists():raise ValueError('invalid input accepted')
        old=dst.read_bytes();repeat=subprocess.run(cmd,capture_output=True,timeout=25)
        if repeat.returncode==0 or dst.read_bytes()!=old:raise ValueError('output overwritten')
    fingerprint=hashlib.sha256(json.dumps([p['domains'],p['algebra']['policy'],expected],ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()).hexdigest()
    return {'validator':VALIDATOR,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':groups,'valid_cases':groups}
