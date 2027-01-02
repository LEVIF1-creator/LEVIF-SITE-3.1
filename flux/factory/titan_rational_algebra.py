"""Exact rational compositional dataflow prototype, isolated from TITAN production.
The numerator and denominator are independently validated existing integer ASTs.
No executable input, no float rounding, and no market/qualification claims.
"""
import hashlib,itertools,json,math,time
from fractions import Fraction
import titan_dataflow as df

def canonical_program(program):
    if not isinstance(program,dict) or set(program)!={'schema','fields','policy','numerator','denominator'} or program['schema']!=2:raise df.Invalid('rational schema')
    def scalar(e):return df.canonical_program({'schema':1,'fields':program['fields'],'policy':program['policy'],'expression':e})['expression']
    n,d=scalar(program['numerator']),scalar(program['denominator'])
    # Exact ratio only. Existing floor/mean_floor could silently change semantics.
    def exact(e):
        if e[0] in ('floor_div',) or e[:2]==['agg','mean_floor']:raise df.Invalid('rounded ratio')
        for a in e[1:]:
            if isinstance(a,list):exact(a)
    exact(n);exact(d)
    if df.complexity(df.canonical(n))+df.complexity(df.canonical(d))>40:raise df.Invalid('rational complexity')
    return {'schema':2,'fields':list(program['fields']),'policy':program['policy'],'numerator':n,'denominator':d}

def run(program,rows):
    p=canonical_program(program);num,den=df.canonical(p['numerator']),df.canonical(p['denominator']);result=[]
    for group,unit,values,excluded in df.prepare(p['fields'],p['policy'],rows):
        a=df.group_value(num,values) if values else None;b=df.group_value(den,values) if values else None
        if a is None or b is None or b==0:reduced=(None,None)
        else:
            if max(abs(a),abs(b))>df.MAX_RESULT:raise df.Invalid('rational output bounds')
            divisor=math.gcd(a,b);sign=-1 if b<0 else 1;reduced=(sign*a//divisor,sign*b//divisor)
        result.append([group,unit,len(values),excluded,*reduced])
    return result

def oracle(program,rows):
    """Independent integer-expression differential oracle, not the new executor."""
    p=canonical_program(program)
    def measure(e):return df.independent_oracle({'schema':1,'fields':p['fields'],'policy':p['policy'],'expression':e},rows)
    a,b=measure(p['numerator']),measure(p['denominator']);result=[]
    if [r[:4] for r in a]!=[r[:4] for r in b]:raise AssertionError('group mismatch')
    for left,right in zip(a,b):
        if left[-1] is None or right[-1] in (None,0):pair=[None,None]
        else:
            f=Fraction(left[-1],right[-1]);pair=[f.numerator,f.denominator]
        result.append([*left[:4],*pair])
    return result

def synthesize(fields,policy,train,holdout,max_seconds=4,max_pairs=25000):
    """Enumerate reusable aggregate algebra; choose with training, validate holdout.
    No source title/role label enters the mathematical identity.
    """
    if not isinstance(fields,list) or not 1<=len(fields)<=4 or fields!=list('abcd'[:len(fields)]) or policy not in ('all','observed'):raise df.Invalid('bounded schema')
    if not train or not holdout or len(train)>10 or len(holdout)>10:raise df.Invalid('held-out examples required')
    start=time.monotonic();pool={};groups=[];targets=[]
    for rows,expected in train:
        part=df.prepare(fields,policy,rows)
        if [x[:4] for x in expected]!=[[g,u,len(v),excluded] for g,u,v,excluded in part]:raise df.Invalid('example group coverage')
        groups.extend(v for _,_,v,_ in part);targets.extend((x[-2],x[-1]) for x in expected)
    if len(groups)>160:raise df.Invalid('sample bound')
    leaves=[('field',f) for f in fields];base={('agg','sum',l) for l in leaves}|{('agg','sum',('const',1))}
    for l,r in itertools.product(leaves,repeat=2):
        for op in ('add','sub','mul'):
            base.add(df.canonical(('agg','sum',(op,l,r))))
    atoms=set(base)
    for a,b in itertools.product(base,repeat=2):
        for op in ('add','sub','mul'):
            e=df.canonical((op,a,b))
            if df.complexity(e)<=15:atoms.add(e)
    for e in sorted(atoms,key=lambda z:(df.complexity(z),repr(z))):
        if time.monotonic()-start>max_seconds:return {'status':'deferred','phase':'atoms'}
        try:vector=tuple(df.group_value(e,g) if g else None for g in groups)
        except df.Invalid:continue
        # Same training vector -> use minimal AST; held-out data still mandatory.
        pool.setdefault(vector,e)
    candidates=[];examined=0
    vectors=list(pool.items())
    for a,n in vectors:
        for b,d in vectors:
            examined+=1
            if examined>max_pairs or time.monotonic()-start>max_seconds:break
            compatible=True
            for x,y,(tn,td) in zip(a,b,targets):
                if x is None or y in (None,0):
                    if (tn,td)!=(None,None):compatible=False;break
                elif tn is None or td is None or x*td!=y*tn:compatible=False;break
            if compatible:candidates.append((df.complexity(n)+df.complexity(d),n,d))
        if examined>max_pairs or time.monotonic()-start>max_seconds:break
    for _,n,d in sorted(candidates,key=lambda x:(x[0],repr(x[1]),repr(x[2]))):
        try:p=canonical_program({'schema':2,'fields':fields,'policy':policy,'numerator':n,'denominator':d})
        except df.Invalid:continue
        try:
            if all(run(p,r)==e and oracle(p,r)==e for r,e in holdout):return {'status':'candidate','program':p,'pairs':examined,'atoms':len(pool),'seconds':round(time.monotonic()-start,3),'training_matches':len(candidates)}
        except df.Invalid:continue
    return {'status':'no_fit','pairs':examined,'atoms':len(pool),'seconds':round(time.monotonic()-start,3),'training_matches':len(candidates)}
