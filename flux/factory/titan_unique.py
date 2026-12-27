"""Conservative structural duplicate audit; never deletes or merges products."""
import ast,hashlib
from collections import defaultdict

def signature(body):
    tree=ast.parse(body.strip())
    # Ignore source formatting and comments, retain literals and identifiers.
    return hashlib.sha256(ast.dump(tree,include_attributes=False).encode()).hexdigest()

def audit(programs):
    groups=defaultdict(list)
    for sku,(header,columns,fixture,expected,body) in sorted(programs.items()):
        groups[(tuple(header.split(",")),tuple(columns.split(",")),signature(body))].append(sku)
    duplicates=[v for v in groups.values() if len(v)>1]
    return {"registered":len(programs),"structurally_distinct":len(groups),"duplicate_groups":duplicates,"semantic_equivalence_proven":False,"deleted":0}


# Independent capability validation. This module is in the legacy runtime allowlist.
"""Independent differential validator for generated arithmetic capabilities.

Never accept model-provided code, fixtures, success flags or hashes.
The compiler emits Python from a closed grammar; this verifier interprets
the token stream independently, using exact rational arithmetic.
"""
import csv,hashlib,io,json,math,random,subprocess,sys,tempfile
from fractions import Fraction
from pathlib import Path

VALIDATOR_VERSION="formula-v1-rational-corpus-1"

def oracle(tokens,values):
    stack=[]
    for t in tokens:
        if t in values:stack.append(Fraction(values[t]))
        elif t in ("0","1","100","10000"):stack.append(Fraction(int(t)))
        else:
            right,left=stack.pop(),stack.pop()
            if t=="add":value=left+right
            elif t=="sub":value=left-right
            elif t=="mul":value=left*right
            elif t=="floor_div":value=Fraction(math.floor(left/right))
            elif t=="min":value=left if left<=right else right
            elif t=="max":value=left if left>=right else right
            else:raise ValueError("unexpected token")
            stack.append(value)
    if len(stack)!=1 or stack[0].denominator!=1:raise ValueError("invalid result")
    return int(stack[0])

def digest_source(definition):
    from build_utilities import source
    h,c,_,_,body=definition
    return hashlib.sha256(source(h,c,body).encode("utf8")).hexdigest()

def verify(spec,definition):
    from build_utilities import source
    fields=definition[0].split(",")[1:]
    tokens=spec["expression"]
    if fields!=list("abcd"[:len(fields)]) or not 2<=len(fields)<=4:
        raise ValueError("invalid roles")
    rng=random.Random(741092)
    corpus=[tuple([v]*len(fields)) for v in (0,1,2,100,10**9)]
    corpus.extend(tuple(rng.choice((0,1,2,7,99,100,10000,10**9)) for _ in fields) for _ in range(24))
    corpus.extend(tuple(rng.randrange(0,10**6) for _ in fields) for _ in range(48))
    # Paired inputs differing in one role establish that every role matters.
    base_rows=[tuple(rng.randrange(2,1000) for _ in fields) for _ in range(12)]
    pairs=[]
    for index in range(len(fields)):
        for row in base_rows:
            changed=list(row);changed[index]+=123
            pairs.append((index,len(corpus),len(corpus)+1))
            corpus.extend([row,tuple(changed)])
    expected=[]
    valid=[]
    invalid=[]
    for index,row in enumerate(corpus):
        try:value=oracle(tokens,dict(zip(fields,row)))
        except ZeroDivisionError:
            expected.append(None)
            invalid.append(row)
        else:
            expected.append(str(value))
            valid.append((str(index),row,str(value)))
    if len(valid)<16 or len({v for v in expected if v is not None})<2:
        raise ValueError("insufficient valid and varied outputs")
    if any(not any(expected[a] is not None and expected[b] is not None and expected[a]!=expected[b] for k,a,b in pairs if k==index) for index in range(len(fields))):
        raise ValueError("input role has no demonstrated effect")
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        app=root/"app.py"
        app.write_text(source(definition[0],definition[1],definition[4]),encoding="utf8")
        def run(rows,name,accept):
            inp=root/(name+".csv");out=root/(name+"-result.csv")
            with inp.open("w",encoding="utf8",newline="") as f:
                w=csv.writer(f);w.writerow(["record_id",*fields]);w.writerows(rows)
            proc=subprocess.run([sys.executable,"-I",str(app),str(inp),str(out)],cwd=root,timeout=20,capture_output=True)
            if not accept:
                if proc.returncode==0 or out.exists():raise ValueError("invalid input accepted")
                return None
            if proc.returncode or not out.is_file():raise ValueError("independent execution failed")
            with out.open(encoding="utf8",newline="") as f:return list(csv.reader(f))
        actual=run([[record,*row] for record,row,_ in valid],"independent",True)
        wanted=[["record_id","result"]]+[[record,value] for record,_,value in valid]
        if actual!=wanted:raise ValueError("independent result mismatch")
        if invalid:run([["Z",*invalid[0]]],"zero-divisor",False)
        run([["Z",-1,*([0]*(len(fields)-1))]],"negative",False)
        run([["Z",10**9+1,*([0]*(len(fields)-1))]],"bound",False)
        run([["Z",*valid[0][1]],["Z",*valid[0][1]]],"duplicate",False)
    fingerprint=hashlib.sha256(json.dumps([len(fields),expected],separators=(",",":")).encode()).hexdigest()
    return {"validator":VALIDATOR_VERSION,"code_sha256":digest_source(definition),"fingerprint":fingerprint,
            "cases":len(corpus),"valid_cases":len(valid),"commercial_approval":False}


GROUP_VALIDATOR_VERSION="group-formula-v1-independent-corpus-1"

def verify_group_formula(spec,definition):
    """Check learned arithmetic independently, then differential dataset tests.

    The reference groups independently calculated values, not the generated
    program's output. Permutations, invalid rows and uneven groups are tested.
    """
    from titan_intelligence import compile_formula
    from build_utilities import source
    # Reuse the independent scalar proof to reject dead inputs and trivial output.
    scalar=verify(spec,compile_formula(spec))
    roles=definition[0].split(",")[2:]
    if roles!=list("abcd"[:len(roles)]) or not 2<=len(roles)<=4:
        raise ValueError("invalid roles")
    reduction=spec["reduction"]
    if reduction not in ("sum","min","max","mean_floor"):raise ValueError("invalid group reduction")
    rng=random.Random(92113)
    # This corpus is separate from the compiler fixtures and scalar verifier.
    datasets=[]
    attempts=0
    for dataset_index in range(12):
        data=[]
        for index in range(25+dataset_index):
            attempts+=1
            values=tuple(rng.choice((0,1,7,100,10**9)) if index%3==0 else rng.randrange(0,100000) for _ in roles)
            try:value=oracle(spec["expression"],dict(zip(roles,values)))
            except ZeroDivisionError:continue
            group=("A","B","C,quoted","Équipe")[index%4] if index%5 else "solo"
            data.append(([group,"R"+str(index),*values],value))
        if data:datasets.append(data)
    if sum(map(len,datasets))<100:raise ValueError("insufficient valid and varied outputs")
    def expected(data):
        keys=sorted({row[0] for row,_ in data})
        result=[["group_id","count","result"]]
        for key in keys:
            vals=sorted(value for row,value in data if row[0]==key)
            total=sum(vals)
            reduced={"sum":total,"min":vals[0],"max":vals[-1],"mean_floor":math.floor(Fraction(total,len(vals)))}[reduction]
            result.append([key,str(len(vals)),str(reduced)])
        return result
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        app=root/"app.py"
        app.write_text(source(definition[0],definition[1],definition[4]),encoding="utf8")
        def run(rows,name,accept=True):
            inp=root/(name+".csv");out=root/(name+"-result.csv")
            with inp.open("w",encoding="utf8",newline="") as f:
                w=csv.writer(f);w.writerow(["group_id","record_id",*roles]);w.writerows(rows)
            proc=subprocess.run([sys.executable,"-I",str(app),str(inp),str(out)],cwd=root,timeout=20,capture_output=True)
            if not accept:
                if proc.returncode==0 or out.exists():raise ValueError("invalid input accepted")
                return None
            if proc.returncode or not out.is_file():raise ValueError("independent execution failed")
            with out.open(encoding="utf8",newline="") as f:return list(csv.reader(f))
        fingerprints=[]
        for index,data in enumerate(datasets):
            want=expected(data)
            if run([r for r,_ in data],"group"+str(index))!=want:
                raise ValueError("independent result mismatch")
            fingerprints.append(want)
        sample=datasets[0]
        if run([r for r,_ in reversed(sample)],"permutation")!=expected(sample):
            raise ValueError("independent result mismatch")
        if run([],"empty")!=[["group_id","count","result"]]:
            raise ValueError("independent result mismatch")
        row=sample[0][0]
        run([row,row],"duplicate",False)
        run([["","Z",*row[2:]]],"missing-group",False)
        run([["A","Z",-1,*row[3:]]],"negative",False)
        run([["A","Z",10**9+1,*row[3:]]],"bound",False)
        run([["A",str(j),*row[2:]] for j in range(10001)],"row-limit",False)
    fingerprint=hashlib.sha256(json.dumps([len(roles),fingerprints],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    return {"validator":GROUP_VALIDATOR_VERSION,"code_sha256":digest_source(definition),"fingerprint":fingerprint,
            "cases":attempts,"valid_cases":sum(map(len,datasets)),"scalar_cases":scalar["cases"],"commercial_approval":False}


HISTOGRAM_VALIDATOR_VERSION="histogram-v1-linear-count-corpus-1"
def verify_histogram(spec,definition):
    """Independent linear-count oracle against the generated, bounded program."""
    from build_utilities import source
    from titan_intelligence import HISTOGRAM_HEADER,HISTOGRAM_COLUMNS
    if spec!={"kind":"histogram"} or definition[:2]!=(HISTOGRAM_HEADER,HISTOGRAM_COLUMNS):
        raise ValueError("invalid histogram definition")
    rng=random.Random(741094)
    rows=[];expected=[HISTOGRAM_COLUMNS.split(",")]
    for index in range(120):
        group=f"G{index:03d}"
        bounds=sorted(rng.sample(range(0,51),rng.randint(1,10)))
        values=[rng.randrange(0,100) for _ in range(rng.randrange(0,70))]
        # Exact boundary, overflow and zero-frequency classes must not disappear.
        if index%2: values+=bounds+[0,10**12]
        rows.extend(("bound",group,"",v) for v in bounds)
        rows.extend(("observation",group,f"R{i}",v) for i,v in enumerate(values))
        previous=0
        for j,b in enumerate(bounds):
            cumulative=sum(v<=b for v in values)
            expected.append([group,str(bounds[j-1]) if j else "",str(b),str(cumulative-previous),str(cumulative)])
            previous=cumulative
        expected.append([group,str(bounds[-1]),"",str(len(values)-previous),str(len(values))])
    rng.shuffle(rows)
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/"app.py"
        app.write_text(source(definition[0],definition[1],definition[4]),encoding="utf8")
        def run(items,name,valid=True):
            inp=root/(name+".csv");out=root/(name+"-result.csv")
            with inp.open("w",encoding="utf8",newline="") as f:
                w=csv.writer(f);w.writerow(HISTOGRAM_HEADER.split(","));w.writerows(items)
            proc=subprocess.run([sys.executable,"-I",str(app),str(inp),str(out)],cwd=root,timeout=20,capture_output=True)
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError("invalid input accepted")
                return None
            if proc.returncode or not out.is_file():raise ValueError("independent execution failed")
            with out.open(encoding="utf8",newline="") as f:return list(csv.reader(f))
        for items,name in ((rows,"shuffled"),(list(reversed(rows)),"reversed")):
            if run(items,name)!=expected:raise ValueError("independent result mismatch")
        if run([],"empty")!=expected[:1]:raise ValueError("independent result mismatch")
        good=[("bound","A","",10),("observation","A","R",2)]
        invalids=[good+[("bound","A","",10)],good+[("observation","A","R",3)],
            [("observation","A","R",3)],good+[("observation","A","X",-1)],
            good+[("observation","A","X",10**12+1)],good+[("bound","A","R2",20)],
            [("bound","＝unsafe","",10)],[("what","A","",10)],
            [("bound","A","",i) for i in range(101)],good+[("observation","A","X","1.5")]]
        for i,bad in enumerate(invalids):run(bad,f"bad{i}",False)
    fingerprint=hashlib.sha256(json.dumps(expected,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    return {"validator":HISTOGRAM_VALIDATOR_VERSION,"code_sha256":digest_source(definition),"fingerprint":fingerprint,"cases":120+len(invalids),"valid_cases":120,"rows":len(rows),"output_rows":len(expected)-1}

SEQUENCE_VALIDATOR_VERSION="sequence-gap-v1-enumeration-corpus-1"
def verify_sequence_gap(spec,definition):
    """Independent enumeration for small ranges, plus wide sparse and stress cases."""
    from build_utilities import source
    from titan_intelligence import SEQUENCE_HEADER,SEQUENCE_COLUMNS
    if spec!={"kind":"sequence_gap"} or definition[:2]!=(SEQUENCE_HEADER,SEQUENCE_COLUMNS):raise ValueError("invalid sequence definition")
    rng=random.Random(137);rows=[];expected=[]
    for i in range(120):
        g=f"G{i:03d}";first=rng.randrange(1,10);last=rng.randrange(first,40)
        vals=[rng.randrange(0,45) for _ in range(rng.randrange(0,90))]
        rows.append(("range",g,"",first,last))
        rows.extend(("observed",g,v,"","") for v in vals)
        intervals=[]
        for v in (v for v in range(first,last+1) if v not in vals):
            if not intervals or v!=intervals[-1][-1]+1:intervals.append([v])
            else:intervals[-1].append(v)
        expected.extend((g,"absent_expected_indices",part[0],part[-1],len(part)) for part in intervals)
        for v in set(vals):
            if v<first or v>last:expected.append((g,"outside_expected_range",v,v,vals.count(v)))
            if vals.count(v)>1:expected.append((g,"duplicate_index",v,v,vals.count(v)-1))
    rng.shuffle(rows)
    def table(items):return [SEQUENCE_COLUMNS.split(",")]+[[str(v) for v in row] for row in sorted(items)]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/"app.py"
        app.write_text(source(definition[0],definition[1],definition[4]),encoding="utf8")
        def run(items,name,valid=True):
            inp=root/(name+".csv");out=root/(name+"-result.csv")
            with inp.open("w",encoding="utf8",newline="") as f:csv.writer(f).writerows([SEQUENCE_HEADER.split(",")]+items)
            proc=subprocess.run([sys.executable,"-I",str(app),str(inp),str(out)],cwd=root,timeout=20,capture_output=True)
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError("invalid sequence input accepted")
                return None
            if proc.returncode or not out.is_file():raise ValueError("independent sequence execution failed")
            with out.open(encoding="utf8",newline="") as f:return list(csv.reader(f))
        for items,name in ((rows,"shuffled"),(list(reversed(rows)),"reversed")):
            if run(items,name)!=table(expected):raise ValueError("sequence oracle mismatch")
        if run([],"empty")!=table([]):raise ValueError("empty mismatch")
        maximum=10**12
        if run([("range","A","",0,maximum),("observed","A",0,"",""),("observed","A",maximum,"","")],"wide")!=table([("A","absent_expected_indices",1,maximum-1,maximum-1)]):raise ValueError("wide mismatch")
        bulk=[("range",f"S{i}","",1,1000) for i in range(20)]+[("observed",f"S{g}",i,"","") for g in range(20) for i in range(1,1000)]
        if run(bulk,"stress")!=table([(f"S{i}","absent_expected_indices",1000,1000,1) for i in range(20)]):raise ValueError("stress mismatch")
        good=[("range","A","",1,5)]
        invalids=[good+good,[("observed","A",1,"","")],[("range","A","",9,1)],[("range","＝unsafe","",0,1)],
            good+[("observed","A",-1,"","")],good+[("observed","A","1.5","","")],good+[("observed","A",maximum+1,"","")],
            good+[("observed","A",2,1,5)],good+[("invalid","A",2,"","")]]
        for i,bad in enumerate(invalids):run(bad,f"bad{i}",False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    return {"validator":SEQUENCE_VALIDATOR_VERSION,"code_sha256":digest_source(definition),"fingerprint":fingerprint,"cases":123+len(invalids),"valid_cases":123,"rows":len(rows),"output_rows":len(expected),"stress_rows":20000}

TERMINOLOGY_VALIDATOR_VERSION="terminology-v1-slice-dp-corpus-1"
def verify_terminology(spec,definition):
    """Independent naive matching and dynamic program for nonoverlapping spans."""
    import re,unicodedata
    from build_utilities import source
    from titan_intelligence import TERMINOLOGY_HEADER,TERMINOLOGY_COLUMNS
    if spec!={"kind":"terminology"} or definition[:2]!=(TERMINOLOGY_HEADER,TERMINOLOGY_COLUMNS):raise ValueError("invalid terminology contract")
    def tok(s):return tuple(re.findall(r'\w+|[^\w\s]',unicodedata.normalize('NFC',unicodedata.normalize('NFC',s).casefold())))
    def hits(hay,needle):return {(i,i+len(needle)) for i in range(len(hay)-len(needle)+1) if hay[i:i+len(needle)]==needle}
    def maximum(hay,intervals):
        ends={}
        for a,b in intervals:ends.setdefault(b,[]).append(a)
        dp=[0]*(len(hay)+1)
        for j in range(1,len(dp)):dp[j]=max([dp[j-1]]+[dp[a]+1 for a in ends.get(j,[])])
        return dp[-1]
    def oracle(rows):
        glossary={};result=[]
        for kind,key,sl,tl,s,t in rows:
            if kind=='term':glossary.setdefault((sl,tl,key),(tok(s),[]))[1].append(tok(t))
        for kind,key,sl,tl,s,t in rows:
            if kind!='segment':continue
            a,b=tok(s),tok(t);sub=[]
            for (src,dst,term),(phrase,targets) in glossary.items():
                if (src,dst)!=(sl,tl):continue
                n=maximum(a,hits(a,phrase))
                if not n:continue
                m=maximum(b,set().union(*(hits(b,v) for v in targets)))
                sub.append((key,term,n,m,'missing_target' if not m else 'present' if n==m else 'occurrence_review'))
            result.extend(sub or [(key,'',0,0,'no_glossary_term')])
        return result
    rng=random.Random(2743);rows=[];expected=[]
    for i in range(120):
        case=[]
        for j in range(12):
            phrase=f'm{i}w{j}' if j%2 else f'm{i}w{j} terme';target=f't{i}w{j}'
            case.extend([('term',f'T{i}-{j}','fr','en',phrase,target),('term',f'T{i}-{j}','fr','en',phrase,target+' ext')])
        for k in range(20):
            xs=' '.join(rng.choice([f'm{i}w{j}',f'm{i}w{j} terme',f'xm{i}w{j}']) for j in rng.sample(range(12),5))
            ys=' '.join(rng.choice([f't{i}w{j}',f't{i}w{j} ext',f'xt{i}w{j}']) for j in rng.sample(range(12),5))
            case.append(('segment',f'S{i:03}-{k:02}','fr','en',xs,ys))
        expected.extend(oracle(case));rows.extend(case)
    rng.shuffle(rows)
    def table(items):return [TERMINOLOGY_COLUMNS.split(',')]+[[str(v) for v in row] for row in sorted(items)]
    explicit=[('term','T1','fr','en','café','coffee'),('term','T1','fr','en','CAFÉ','coffee shop'),('term','T2','fr','en','carte bleue','credit card'),('term','T3','de','en','Straße','street'),('term','T4','en','fr','very very','carte bleue'),('term','T4','en','fr','very very','bleue'),('segment','S1','fr','en','CAFE\u0301, carte bleue, café.','Coffee shop, credit card.'),('segment','S2','fr','en','cafétéria, carte bleuette','coffee'),('segment','S3','de','en','STRASSE','street'),('segment','S4','fr','en','café','coffees'),('segment','S5','fr','en','café',''),('segment','S6','en','fr','very very very','carte bleue')]
    bulk=[('term',f'T{i:04d}','fr','en',f'mot{i:04d}',f'word{i:04d}') for i in range(5000)]+[('segment',f'S{i:05d}','fr','en',f'mot{i%5000:04d}',f'word{i%5000:04d}' if i%2 else 'absent') for i in range(15000)]
    bulk_expected=[(f'S{i:05d}',f'T{i%5000:04d}',1,i%2,'present' if i%2 else 'missing_target') for i in range(15000)]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([TERMINOLOGY_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid terminology input accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent terminology execution failed: '+proc.stderr.decode('utf8',errors='replace')[-200:])
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(explicit,oracle(explicit),'unicode'),(bulk,bulk_expected,'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('terminology oracle mismatch: '+name)
        term=('term','A','fr','en','café','coffee');seg=('segment','S','fr','en','café','coffee')
        invalids=[[term,term],[term,('term','B','fr','en','CAFÉ','espresso')],[term,('term','A','fr','en','autre','coffee')],[term,seg,seg],[('term','!','fr','en','café','coffee')],[term,('segment','S','fr','ja','café','x')],[term,('segment','S','de','en','Straße','street')],[('term','A','fr','en','a\x00','a')],[('term','A','fr','en','a','')],[('term','A','fr','en','a',' '.join(['a']*17))]]
        for i,bad in enumerate(invalids):run(bad,f'bad{i}',False)
        bounded=[('term','T','fr','en',' '.join(['a']*16),'b')]+[('segment',f'LONG{i}','fr','en',' '.join(['a']*100),'b') for i in range(7500)]
        run(bounded,'work_limit',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':TERMINOLOGY_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':125+len(invalids),'valid_cases':124,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}

CAPACITY_ASSIGNMENT_VALIDATOR_VERSION="capacity-assignment-v1-exhaustive-corpus-1"
def verify_capacity_assignment(spec,definition):
    """Independent exhaustive small plans; larger exact known-assignment workload."""
    import itertools
    from build_utilities import source
    from titan_intelligence import CAPACITY_ASSIGNMENT_HEADER,CAPACITY_ASSIGNMENT_COLUMNS
    if spec!={"kind":"capacity_assignment"} or definition[:2]!=(CAPACITY_ASSIGNMENT_HEADER,CAPACITY_ASSIGNMENT_COLUMNS):raise ValueError('invalid capacity assignment definition')
    def oracle(rows):
        cap={r[2]:r[7] for r in rows if r[1]=='pool'};tasks={r[3]:(r[4:7],r[7]) for r in rows if r[1]=='lot'};elig={(r[2],r[4:7]) for r in rows if r[1]=='eligible'};pools=sorted(cap);lots=sorted(tasks);m=len(pools);best=None
        for a in itertools.product(range(m+1),repeat=len(lots)):
            use=dict.fromkeys(pools,0);count=total=0;ok=True
            for k,j in zip(lots,a):
                pair,q=tasks[k]
                if j==m:continue
                p=pools[j];use[p]+=q
                if (p,pair) not in elig or use[p]>cap[p]:ok=False;break
                count+=1;total+=q
            if ok and (best is None or (count,total)>best[:2] or ((count,total)==best[:2] and a<best[2])):best=(count,total,a)
        count,total,a=best;plan=rows[0][0];res=[];use=dict.fromkeys(pools,0)
        for k,j in zip(lots,a):
            pair,q=tasks[k]
            if j==m:res.append((plan,'lot',k,'',q,'','uncovered_capacity' if any((p,pair) in elig for p in pools) else 'no_declared_eligibility'))
            else:
                p=pools[j];use[p]+=q;res.append((plan,'lot',k,p,q,'','proposed_whole_lot'))
        res.extend((plan,'pool','',p,use[p],cap[p]-use[p],'capacity_remaining') for p in pools);res.append((plan,'summary','','',total,len(lots)-count,'all_lots_covered' if count==len(lots) else 'some_lots_uncovered'));return res
    rng=random.Random(2744);pairs=[('fr','en','review'),('fr','de','translation'),('en','fr','review')];rows=[];expected=[]
    for i in range(120):
        p=f'P{i:03d}';case=[(p,'pool',x,'','','','',rng.randrange(0,8)) for x in ('A','B','C')]
        case.extend((p,'eligible',x,'',*c,'') for x in ('A','B','C') for c in pairs if rng.randrange(2))
        case.extend((p,'lot','',f'L{j}',*rng.choice(pairs),rng.randrange(1,7)) for j in range(6));expected.extend(oracle(case));rows.extend(case)
    rng.shuffle(rows)
    example=[('P','pool','A','','','','',5),('P','pool','B','','','','',5),('P','eligible','A','','fr','en','review',''),('P','eligible','A','','fr','de','review',''),('P','eligible','B','','fr','en','review',''),('P','lot','','L1','fr','en','review',5),('P','lot','','L2','fr','de','review',5),('P','lot','','L3','fr','it','review',1)]
    bulk=[];bulk_expected=[]
    for i in range(1000):
        plan=f'Q{i:04}';pools=['A','B','C','D'];pairs=[('fr','en'),('fr','de'),('fr','it'),('fr','es')];local=[]
        for j,(pool,(src,dst)) in enumerate(zip(pools,pairs)):
            bulk.append((plan,'pool',pool,'','','','',7))
            for k,role in enumerate(('review','translation')):
                lot=f'L{2*j+k}';units=3+k;bulk.append((plan,'eligible',pool,'',src,dst,role,''));bulk.append((plan,'lot','',lot,src,dst,role,units));local.append((plan,'lot',lot,pool,units,'','proposed_whole_lot'))
        bulk_expected.extend(local+[(plan,'pool','',pool,7,0,'capacity_remaining') for pool in pools]+[(plan,'summary','','',28,0,'all_lots_covered')])
    def table(items):return [CAPACITY_ASSIGNMENT_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([CAPACITY_ASSIGNMENT_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid capacity input accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent capacity execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'flexible'),(bulk,bulk_expected,'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('capacity oracle mismatch: '+name)
        invalids=[example+example[:1],example+[('P','eligible','X','','fr','en','review','')],example+[('P','lot','','L4','fr','fr','review',2)],example+[('P','lot','','L4','fr','en','review',0)],example+[('P','lot','','L4','fr','en','review',1.2)],example+[('P','eligible','A','','fr','en','review','')]]
        for i,bad in enumerate(invalids):run(bad,f'bad{i}',False)
        # Distinct loads and fully connected pools force a large exact search. The bounded
        # solver must decline rather than report an uncertified partial optimum.
        hard=[('H','pool',f'P{i}','','','','',1000000) for i in range(6)]+[('H','eligible',f'P{i}','','fr','en','review','') for i in range(6)]+[('H','lot','',f'L{i:02d}','fr','en','review',2**i) for i in range(12)]
        run(hard,'state_limit',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':CAPACITY_ASSIGNMENT_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':131,'valid_cases':124,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}

ERROR_BUDGET_VALIDATOR_VERSION="error-budget-v1-minute-enumeration-corpus-1"
def verify_error_budget(spec,definition):
    """Independent minute enumeration on bounded synthetic observations."""
    from fractions import Fraction
    from build_utilities import source
    from titan_intelligence import ERROR_BUDGET_HEADER,ERROR_BUDGET_COLUMNS
    if spec!={"kind":"error_budget"} or definition[:2]!=(ERROR_BUDGET_HEADER,ERROR_BUDGET_COLUMNS):raise ValueError('invalid error budget definition')
    def oracle(rows):
        cfg={r[1]:r[2:] for r in rows if r[0]=='window'};result=[]
        for k,(a,b,target) in sorted(cfg.items()):
            obs=set();bad=set()
            for kind,key,x,y,_ in rows:
                if key!=k:continue
                if kind=='observed':obs.update(range(x,y))
                if kind=='failure':bad.update(range(x,y))
            if not bad<=obs:raise ValueError('invalid oracle input')
            duration=b-a;unknown=duration-len(obs);budget=Fraction(duration*(1000000-target),1000000);best=budget-len(bad);worst=best-unknown
            burn=Fraction(len(bad)*1000000,len(obs)*(1000000-target)) if obs and target<1000000 else None
            status=('breached' if best<0 else 'at_limit' if not unknown and best==0 else 'within_budget' if not unknown else 'within_even_if_unknown' if worst>=0 else 'insufficient_observation')
            result.append((k,duration,len(obs),len(bad),unknown,budget.numerator,budget.denominator,best.numerator,best.denominator,worst.numerator,worst.denominator,burn.numerator if burn is not None else '',burn.denominator if burn is not None else '',status))
        return result
    rng=random.Random(9217);rows=[];expected=[]
    for i in range(120):
        k=f'P{i:03d}';start=rng.randrange(0,100);end=start+rng.randrange(1,101);limit=start+rng.randrange(1,end-start+1)
        case=[('window',k,start,end,rng.choice([0,900000,950000,990000,999900,1000000])),('observed',k,start,limit,'')]
        case.extend(('failure',k,a,b,'') for a,b in (sorted(rng.sample(range(start,limit+1),2)) for _ in range(6)))
        expected.extend(oracle(case));rows.extend(case)
    rng.shuffle(rows)
    example=[('window','A',0,100,990000),('observed','A',0,50,''),('observed','A',50,100,''),('failure','A',10,11,''),('failure','A',10,11,''),('window','B',0,100,990000),('observed','B',0,99,''),('window','C',0,100,1000000),('observed','C',0,100,''),('failure','C',5,6,''),('window','D',0,100,990000),('observed','D',0,95,''),('window','E',0,10,999999)]
    bulk=[];bulk_expected=[]
    for i in range(1000):
        k=f'Q{i:04}';local=[('window',k,0,1000,990000)]+[('observed',k,j*100,(j+1)*100,'') for j in range(10)]+[('failure',k,j*100+10,j*100+12,'') for j in range(9)];bulk.extend(local);bulk_expected.extend(oracle(local))
    def table(items):return [ERROR_BUDGET_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([ERROR_BUDGET_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid error budget input accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent error budget execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'partial'),(bulk,bulk_expected,'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('error budget oracle mismatch: '+name)
        g=[('window','A',0,10,990000),('observed','A',0,5,'')]
        invalids=[g+g[:1],g+[('failure','A',4,6,'')],g+[('observed','A',5,11,'')],[g[1]],[('window','A',0,10,1000001)],[('window','A',0,0,990000)],[('window','!A',0,10,990000)],g+[('failure','A',1,2,900000)],[('window','A',0,527041,990000)],[('window','A',0,10,1.2)]]
        for i,bad in enumerate(invalids):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':ERROR_BUDGET_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':135,'valid_cases':125,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}

RESTORE_EVIDENCE_VALIDATOR_VERSION="restore-evidence-v1-independent-report-match-1"
def verify_restore_evidence(spec,definition):
    """Independent per-backup filtering of declared test reports."""
    from build_utilities import source
    from titan_intelligence import RESTORE_EVIDENCE_HEADER,RESTORE_EVIDENCE_COLUMNS
    if spec!={"kind":"restore_evidence"} or definition[:2]!=(RESTORE_EVIDENCE_HEADER,RESTORE_EVIDENCE_COLUMNS):raise ValueError('invalid restore evidence definition')
    def oracle(rows):
        b={r[1]:(r[2],r[3]) for r in rows if r[0]=='backup'};rs=[r for r in rows if r[0]=='report'];out=[]
        for key,(scope,start) in sorted(b.items()):
            matches=[r for r in rs if r[1]==key and r[2]==scope and r[3]>=start];pos=[r for r in matches if r[5]=='positive'];latest=sorted(matches,key=lambda r:r[3],reverse=True)
            if not latest: minute='';status='no_matching_report'
            else:
                minute=latest[0][3];o=[r[5] for r in latest if r[3]==minute]
                status='conflicting_latest_reports' if min(o)!=max(o) else 'latest_declared_'+o[0]
            out.append(('backup',key,scope,'',minute,len(matches),len(pos),max((r[3] for r in pos),default=''),status))
        for _,key,scope,t,report,outcome in sorted(rs,key=lambda r:r[4]):
            if key not in b: reason='unknown_backup'
            elif b[key][0]!=scope: reason='scope_mismatch'
            elif t<b[key][1]: reason='before_backup'
            else:continue
            out.append(('report',key,scope,report,t,'','','',reason))
        return out
    rng=random.Random(4411);rows=[]
    for i in range(120):
        k=f'B{i:03d}';start=rng.randrange(20);rows.append(('backup',k,'S',start,'',''))
        for j in range(9):rows.append(('report',k,rng.choice(['S','S','T']),rng.randrange(30),f'R{i:03d}-{j}',rng.choice(['positive','negative','incomplete'])))
    expected=oracle(rows);rng.shuffle(rows)
    example=[('backup','B1','S',10,'',''),('backup','B2','T',20,'',''),('backup','B3','U',0,'',''),('report','B1','S',11,'R1','positive'),('report','B1','S',12,'R2','negative'),('report','B2','X',22,'R3','positive'),('report','B2','T',19,'R4','positive'),('report','B3','U',3,'R5','positive'),('report','B3','U',3,'R6','negative'),('report','M','S',6,'R7','positive')]
    bulk=[];bulk_expected=[]
    for i in range(1000):
        k=f'B{i:04d}';local=[('backup',k,'S',10,'','')]+[('report',k,'S',11+j,f'R{i:04d}-{j:02d}','positive' if j<18 else 'negative') for j in range(19)];bulk.extend(local);bulk_expected.extend(oracle(local))
    def table(items):return [RESTORE_EVIDENCE_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([RESTORE_EVIDENCE_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid restore evidence input accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent restore evidence execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'latest-outcome'),(bulk,bulk_expected,'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('restore evidence oracle mismatch: '+name)
        g=[('backup','B','S',10,'',''),('report','B','S',11,'R','positive')]
        invalids=[g+g[:1],g+g[1:],g+[('report','B','S',10,'R2','unknown')],g+[('backup','X','S',-1,'','')],g+[('backup','!','S',1,'','')],g+[('backup','X','S',1,'R','')],g+[('backup','X','S',1.2,'','')],g+[('report','B','S',11,'R2','')]]
        for i,bad in enumerate(invalids):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':RESTORE_EVIDENCE_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':133,'valid_cases':125,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}

TICKET_CLASSIFIER_VALIDATOR_VERSION="ticket-classifier-v1-fraction-heldout-1"
def verify_ticket_classifier(spec,definition):
    """Independent probability multiplication with fractions; no training on holdout."""
    import csv,json,random,tempfile,subprocess,sys,re,unicodedata
    from pathlib import Path
    from fractions import Fraction
    from build_utilities import source
    from titan_intelligence import TICKET_CLASSIFIER_HEADER,TICKET_CLASSIFIER_COLUMNS
    LABELS=('affichage','documentation','stocks')
    if spec!={"kind":"ticket_classifier"} or definition[:2]!=(TICKET_CLASSIFIER_HEADER,TICKET_CLASSIFIER_COLUMNS):raise ValueError('invalid ticket classifier definition')
    def oracle(records):
        def words(t):
            return re.findall(r'[^\W_]+',''.join(c for c in unicodedata.normalize('NFKD',t.casefold()) if not unicodedata.combining(c)))
        train=[r for r in records if r[0]=='train'];bags={c:[w for r in train if r[2]==c for w in words(r[3])] for c in LABELS};docs={c:sum(r[2]==c for r in train) for c in LABELS};vocab=set(w for b in bags.values() for w in b);majority=max(LABELS,key=lambda c:(docs[c],-LABELS.index(c)));ans=[];test=covered=correct=baseline=0
        for kind,key,category,body in sorted((r for r in records if r[0]!='train'),key=lambda r:r[1]):
            t=words(body);seen=[w for w in t if w in vocab];suggest='';status='insufficient_known_words'
            if len(seen)>=2 and len(seen)*2>=len(t):
                scores={}
                for c in LABELS:
                    p=Fraction(docs[c],len(train))
                    for w in seen:p*=Fraction(bags[c].count(w)+1,len(bags[c])+len(vocab))
                    scores[c]=p
                rank=sorted(LABELS,key=lambda c:(-scores[c],c));status='ambiguous_review'
                if scores[rank[0]]>=2*scores[rank[1]]:suggest=rank[0];status='suggestion'
            if kind=='test':test+=1;covered+=bool(suggest);correct+=suggest==category;baseline+=majority==category
            ans.append((kind,key,category,suggest,len(seen),len(t),status,'','','',''))
        return ans+[('evaluation','','','','','','heldout_only' if test else 'no_heldout_data',test,covered,correct,baseline)]
    train=[('train', 'A1', 'affichage', 'écran image panneau'), ('train', 'A2', 'affichage', 'écran couleur image'), ('train', 'D1', 'documentation', 'document manuel notice'), ('train', 'D2', 'documentation', 'manuel version document'), ('train', 'S1', 'stocks', 'stock rayon quantité'), ('train', 'S2', 'stocks', 'stock livraison rayon')]
    example=[('train', 'A1', 'affichage', 'écran image panneau'), ('train', 'A2', 'affichage', 'écran couleur image'), ('train', 'D1', 'documentation', 'document manuel notice'), ('train', 'D2', 'documentation', 'manuel version document'), ('train', 'S1', 'stocks', 'stock rayon quantité'), ('train', 'S2', 'stocks', 'stock livraison rayon'), ('test', 'T1', 'affichage', 'écran panneau couleur'), ('test', 'T2', 'stocks', 'stock quantité livraison'), ('test', 'T3', 'documentation', 'manuel notice version'), ('predict', 'P1', '', 'stock stock livraison'), ('predict', 'P2', '', 'monde inconnu'), ('predict', 'P3', '', 'écran stock'), ('predict', 'P4', '', 'notice')]
    rng=random.Random(741);vocab=['écran','image','panneau','couleur','document','manuel','notice','version','stock','rayon','quantité','livraison','inconnu'];rows=train+[('predict',f'P{i:04d}','',' '.join(rng.choices(vocab,k=rng.randrange(1,20)))) for i in range(500)];expected=oracle(rows);rng.shuffle(rows)
    bulk=example+[('predict',f'Q{i:05d}','','stock quantité livraison' if i%2 else 'écran panneau couleur') for i in range(20000-len(example))];bulk_expected=oracle(bulk)
    def table(items):return [TICKET_CLASSIFIER_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([TICKET_CLASSIFIER_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid ticket data accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent ticket execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        more=example+[('test','Z','stocks','document notice notice')]
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'heldout'),(bulk,bulk_expected,'stress'),([],[],'empty'),(more,oracle(more),'holdout-independent')):
            if run(items,name)!=table(want):raise ValueError('ticket oracle mismatch: '+name)
        invalids=[example+[('test','X','affichage','IMAGE panneau ECRAN')],example+[('train','X','stocks','image panneau écran')],example+[('predict','A1','','stock rayon')],example+[('test','X','bad','stock rayon')],example+[('predict','X','stocks','stock rayon')],example+[('predict','X','','')],example+[('predict','X','','word '*65)],example+[('test','X','stocks','écran panneau couleur')],train,example[1:]]
        for i,bad in enumerate(invalids):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':TICKET_CLASSIFIER_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':516,'valid_cases':506,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}


PRICE_GRID_VALIDATOR_VERSION="price-grid-v1-independent-version-match-1"
def verify_price_grid(spec,definition):
    """Independent sort/group oracle on exact tariffs, no currency conversion."""
    import csv,json,random,tempfile,subprocess,sys
    from pathlib import Path
    from build_utilities import source
    from titan_intelligence import PRICE_GRID_HEADER,PRICE_GRID_COLUMNS
    if spec!={"kind":"price_grid"} or definition[:2]!=(PRICE_GRID_HEADER,PRICE_GRID_COLUMNS):raise ValueError("invalid price grid definition")
    def oracle(records):
        if not records:return []
        result=[]
        versions={side:next(r[1] for r in records if r[0]==side) for side in ('old','new')}
        from itertools import groupby
        for line,group in groupby(sorted(records,key=lambda r:r[2]),lambda r:r[2]):
            group=list(group);left=[r for r in group if r[0]=='old'];right=[r for r in group if r[0]=='new']
            lp=int(left[0][7]) if len(left)==1 else '';rp=int(right[0][7]) if len(right)==1 else '';delta='';m=''
            if max(len(left),len(right))>1:st='ambiguous_duplicate'
            elif len(left)==0:st='added'
            elif len(right)==0:st='removed'
            else:
                l,r=left[0],right[0];diff=[name for i,name in enumerate(('currency','unit','conditions','base_quantity'),3) if (int(l[i])!=int(r[i]) if i==6 else l[i]!=r[i])]
                if diff:st='not_comparable';m='+'.join(diff)
                else:
                    delta=rp-lp
                    st=('decreased','unchanged','increased')[(delta>0)-(delta<0)+1]
            result.append((line,versions['old'],versions['new'],len(left),len(right),lp,rp,delta,st,m))
        return result

    example=[('old', 'V1', 'A', 'EUR', 'piece', 'STD', '1', '100'), ('new', 'V2', 'A', 'EUR', 'piece', 'STD', '1', '125'), ('old', 'V1', 'B', 'EUR', 'lot', 'STD', '10', '1000'), ('new', 'V2', 'B', 'USD', 'lot', 'STD', '10', '900'), ('old', 'V1', 'C', 'EUR', 'piece', 'STD', '1', '50'), ('new', 'V2', 'D', 'EUR', 'piece', 'STD', '1', '80')]
    rng=random.Random(9217)
    rows=list(example)
    for i in range(300):
        key=f"R{i:04d}";price=rng.randrange(100000);qty=str(rng.randrange(1,100))
        a=('old','V1',key,'EUR','piece','STD',qty,str(price))
        b=('new','V2',key,'EUR' if i%5 else 'USD','piece' if i%7 else 'lot','STD' if i%11 else 'PROMO',qty if i%13 else str(int(qty)+1),str(rng.randrange(100000)))
        rows.append(a)
        if i%17:rows.append(b)
        if i%19==0:rows.append(a)
    expected=oracle(rows);rng.shuffle(rows)
    bulk=[]
    for i in range(10000):
        key=f"Q{i:05d}";p=i%10000
        bulk.extend([('old','V1',key,'EUR','piece','STD','1',str(p)),('new','V2',key,'EUR' if i%4 else 'USD','piece','STD','1',str(p+1))])
    def table(items):return [PRICE_GRID_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([PRICE_GRID_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid price table accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent price grid execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'fixture'),(bulk,oracle(bulk),'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('price grid oracle mismatch: '+name)
        base=list(example[0]);invalid=[]
        for index,value in ((0,'other'),(1,'V3'),(2,'=unsafe'),(3,'eur'),(4,''),(5,'all conditions'),(6,'0'),(6,'1.2'),(7,'-1'),(7,'1000000000001')):
            modified=base.copy();modified[index]=value;invalid.append(example+[tuple(modified)])
        invalid.extend([[row for row in example if row[0]=='old'],[tuple([row[0],'V1',*row[2:]]) for row in example]])
        for i,bad in enumerate(invalid):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':PRICE_GRID_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':312,'valid_cases':300,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}


COMPLAINT_QUEUE_VALIDATOR_VERSION="complaint-queue-v1-independent-policy-match-1"
def verify_complaint_queue(spec,definition):
    """Independent per-queue filter and order oracle on declared data."""
    import csv,json,random,tempfile,subprocess,sys
    from pathlib import Path
    from build_utilities import source
    from titan_intelligence import COMPLAINT_QUEUE_HEADER,COMPLAINT_QUEUE_COLUMNS
    if spec!={"kind":"complaint_queue"} or definition[:2]!=(COMPLAINT_QUEUE_HEADER,COMPLAINT_QUEUE_COLUMNS):raise ValueError("invalid complaint definition")
    def oracle(records):
        if not records:return []
        now=int(next(r[5] for r in records if r[0]=='snapshot'))
        pol=[r for r in records if r[0]=='policy']
        ts=[r for r in records if r[0]=='ticket' and r[6]=='open']
        result=[]
        unknown=[r for r in ts if r[2] not in [p[2] for p in pol]]
        for queue in sorted(set(p[3] for p in pol)):
            m=[]
            for r in ts:
                for p in pol:
                    if p[2]==r[2] and p[3]==queue:
                        age=now-int(r[4]);due=int(r[4])+int(p[5]);remaining=int(p[5])-age
                        m.append((due,int(r[4]),r[1],r[2],age,remaining))
            if not m:continue
            for rank,(due,opened,key,category,age,remaining) in enumerate(sorted(m),1):
                result.append(('ticket',queue,key,category,age,due,remaining,rank,{True:'overdue',False:'within_target'}[remaining<0] if remaining else 'at_limit','',''))
            result.append(('summary',queue,'','','','','','','open_queue',len(m),sum(x[-1]<0 for x in m)))
        for r in sorted(unknown,key=lambda x:x[1]):result.append(('ticket','',r[1],r[2],now-int(r[4]),'','','','unknown_category_review','',''))
        if unknown:result.append(('summary','','','','','','','','unmapped_open',len(unknown),''))
        return result

    example=[('snapshot', '', '', '', '', '100', ''), ('policy', '', 'billing', 'finance', '', '20', ''), ('policy', '', 'shipping', 'operations', '', '10', ''), ('policy', '', 'returns', 'finance', '', '30', ''), ('ticket', 'A', 'billing', '', '75', '', 'open'), ('ticket', 'B', 'returns', '', '70', '', 'open'), ('ticket', 'C', 'shipping', '', '95', '', 'open'), ('ticket', 'D', 'unknown', '', '85', '', 'open'), ('ticket', 'E', 'billing', '', '50', '', 'closed')]
    rng=random.Random(500)
    rows=example+[('ticket',f'R{i}',rng.choice(['billing','shipping','returns','unknown']),'',str(rng.randrange(101)),'',rng.choice(['open','closed'])) for i in range(500)]
    expected=oracle(rows);rng.shuffle(rows)
    bulk=example[:4]+[('ticket',f'T{i:05}',rng.choice(['billing','shipping','returns','unknown']),'',str(rng.randrange(101)),'','open') for i in range(20000-4)]
    def table(items):return [COMPLAINT_QUEUE_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([COMPLAINT_QUEUE_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid complaint data accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent complaint execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'fixture'),(bulk,oracle(bulk),'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('complaint oracle mismatch: '+name)
        base=list(example[4]);invalid=[]
        for index,value in ((0,'other'),(1,'=unsafe'),(2,''),(3,'queue'),(4,'101'),(4,'-1'),(5,'1'),(6,'unknown')):
            modified=base.copy();modified[index]=value;invalid.append(example+[tuple(modified)])
        invalid.extend([example+[example[0]],example+[example[1]],example[1:],example+[('policy','','new','queue','','0','')]])
        for i,bad in enumerate(invalid):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':COMPLAINT_QUEUE_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':512,'valid_cases':500,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}

CHANNEL_CONTRIBUTION_VALIDATOR_VERSION="channel-contribution-v1-sqlite-oracle-1"
def verify_channel_contribution(spec,definition):
    import csv,json,random,tempfile,subprocess,sys,sqlite3
    from pathlib import Path
    from build_utilities import source
    from titan_intelligence import CHANNEL_CONTRIBUTION_HEADER,CHANNEL_CONTRIBUTION_COLUMNS
    if spec!={"kind":"channel_contribution"} or definition[:2]!=(CHANNEL_CONTRIBUTION_HEADER,CHANNEL_CONTRIBUTION_COLUMNS):raise ValueError("invalid channel contribution definition")
    def oracle(records):
        with sqlite3.connect(':memory:') as db:
            db.execute('create table sales (id text primary key, channel text, currency text, sale integer, cost integer, fee integer)')
            db.executemany('insert into sales values (?,?,?,?,?,?)',[(a,b,c,int(d),None if e=='' else int(e),None if f=='' else int(f)) for a,b,c,d,e,f in records])
            return db.execute("select channel,currency,count(*),sum(sale),coalesce(sum(cost),0),coalesce(sum(fee),0),count(*)-count(cost),count(*)-count(fee),case when count(cost)=count(*) and count(fee)=count(*) then sum(sale-cost-fee) else '' end,case when count(cost)=count(*) and count(fee)=count(*) then 'complete' else 'incomplete_review' end from sales group by channel,currency order by channel,currency").fetchall()
    rng=random.Random(74184)
    def data(n):return [(f'R{i}',f'C{rng.randrange(12)}',rng.choice(('EUR','JPY','USD')),str(rng.randrange(-200000,200001)),'' if rng.randrange(11)==0 else str(rng.randrange(-100000,100001)),'' if rng.randrange(13)==0 else str(rng.randrange(-10000,10001))) for i in range(n)]
    example=[('A', 'web', 'EUR', '10000', '6000', '1000'), ('B', 'web', 'EUR', '-1000', '-500', '-100'), ('C', 'web', 'USD', '12000', '5000', '200'), ('D', 'retail', 'EUR', '2000', '', '0'), ('E', 'retail', 'EUR', '3000', '500', '100')]
    rows=data(500);expected=oracle(rows);rng.shuffle(rows);bulk=data(20000)
    def table(items):return [CHANNEL_CONTRIBUTION_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([CHANNEL_CONTRIBUTION_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid channel data accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent channel execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'fixture'),(bulk,oracle(bulk),'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('channel contribution oracle mismatch: '+name)
        invalid=[[example[0],example[0]],[('=BAD','web','EUR','1','1','1')],[('R','web','eur','1','1','1')],[('R','web','EUR','','1','1')],[('R','web','EUR','1','1.2','1')],[('R','web','EUR','1000000000001','1','1')]]
        for i,bad in enumerate(invalid):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':CHANNEL_CONTRIBUTION_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':506,'valid_cases':500,'rows':len(rows),'output_rows':len(expected),'stress_rows':20000}

RENTAL_ROTATION_VALIDATOR_VERSION="rental-rotation-v1-fraction-oracle-1"
def verify_rental_rotation(spec,definition):
    import csv,json,random,tempfile,subprocess,sys,sqlite3
    from pathlib import Path
    from build_utilities import source
    from titan_intelligence import RENTAL_ROTATION_HEADER,RENTAL_ROTATION_COLUMNS
    if spec!={"kind":"rental_rotation"} or definition[:2]!=(RENTAL_ROTATION_HEADER,RENTAL_ROTATION_COLUMNS):raise ValueError("invalid channel contribution definition")
    from fractions import Fraction
    import random
    def oracle(records):
        groups={}
        for r,rot,cur,k,a,m,h in records:groups.setdefault((rot,cur),[]).append((k,a,m,h))
        out=[]
        for (rot,cur),items in sorted(groups.items()):
            categories={k for k,*_ in items}
            b=[int(a) for k,a,m,h in items if k=='budget']
            t=[int(a) for k,a,m,h in items if k=='transport']
            r=[int(a) for k,a,m,h in items if k=='refurbishment']
            l=[Fraction(int(m)*int(h),60) for k,a,m,h in items if k=='labor']
            missing=[k for k in ('budget','transport','refurbishment','labor') if k not in categories]
            row=[rot,cur,b[0] if b else '',sum(t) if t else '',sum(r) if r else '',int(sum(l)*60) if l else '']
            if missing:out.append(row+['','','','incomplete_review',','.join(missing)]);continue
            cost=sum(t)+sum(r)+sum(l);delta=cost-b[0]
            out.append(row+[int(cost*60),int(cost+Fraction(1,2)),int(delta*60),'over_cap' if delta>0 else 'at_cap' if delta==0 else 'within_cap',''])
        return out
    example=[('A','R1','EUR','budget','1200','',''),('B','R1','EUR','transport','300','',''),('C','R1','EUR','refurbishment','100','',''),('D','R1','EUR','labor','','20','2400'),('E','R2','USD','budget','100','',''),('F','R2','USD','transport','0','',''),('G','R2','USD','refurbishment','0','','')]
    def invalid():
        return [[example[0],example[0]],[example[0],('Z','R1','EUR','budget','10','','')],[('Z','R1','eur','budget','1','','')],[('Z','R1','EUR','labor','7','2','3')],[('Z','R1','EUR','transport','-1','','')],[('Z','R1','EUR','labor','','1','1000000000001')]]
    def data(n,seed):
        rng=random.Random(seed);items=[]
        for i in range(n):
            rot=f'R{i:05}';cur=rng.choice(('EUR','JPY','USD'))
            for kind in ('budget','transport','refurbishment','labor'):
                if rng.randrange(13)==0:continue
                for j in range(1 if kind=='budget' else rng.randint(1,3)):
                    items.append((f'{rot}:{kind}:{j}',rot,cur,kind,'' if kind=='labor' else str(rng.randrange(200000)),str(rng.randrange(600)) if kind=='labor' else '',str(rng.randrange(10000)) if kind=='labor' else ''))
        rng.shuffle(items);return items
    rows=data(500,185);expected=oracle(rows);bulk=data(3000,186)
    def table(items):return [RENTAL_ROTATION_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([RENTAL_ROTATION_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid channel data accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent channel execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'fixture'),(bulk,oracle(bulk),'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('channel contribution oracle mismatch: '+name)
        for i,bad in enumerate(invalid()):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':RENTAL_ROTATION_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':506,'valid_cases':500,'rows':len(rows),'output_rows':len(expected),'stress_rows':len(bulk)}

RECIPE_COST_VALIDATOR_VERSION="recipe-cost-v1-integer-oracle-1"
def verify_recipe_cost(spec,definition):
    import csv,json,random,tempfile,subprocess,sys,sqlite3
    from pathlib import Path
    from build_utilities import source
    from titan_intelligence import RECIPE_COST_HEADER,RECIPE_COST_COLUMNS
    if spec!={"kind":"recipe_cost"} or definition[:2]!=(RECIPE_COST_HEADER,RECIPE_COST_COLUMNS):raise ValueError("invalid channel contribution definition")
    from math import lcm,gcd
    import random
    def oracle(records):
        groups={}
        for row in records:groups.setdefault(row[1:3],[]).append(row)
        result=[]
        for (recipe,currency),rows in sorted(groups.items()):
            head=[r for r in rows if r[3]=='recipe'];items=[r for r in rows if r[3]=='ingredient'];missing=sum(r[8]=='' for r in items)
            if not head or not items or missing:
                result.append([recipe,currency,len(items),missing,'','','','','','','','incomplete_review']);continue
            portions,target=map(int,head[0][10:]);terms=[(int(r[6])*10000*int(r[8]),int(r[7])*int(r[9])*portions) for r in items]
            den=lcm(*(b for _,b in terms));n=sum(a*(den//b) for a,b in terms)
            g=gcd(n,den);n//=g;den//=g;dn=n-target*den;g=gcd(dn,den)
            rounded=n//den+int(2*(n%den)>=den)
            result.append([recipe,currency,len(items),0,portions,target,n,den,rounded,dn//g,den//g,'over_target' if dn>0 else 'at_target' if dn==0 else 'within_target'])
        return result
    example=[('A','R1','EUR','recipe','','','','','','','4','150'),('B','R1','EUR','ingredient','I1','g','400','8000','1000','1000','',''),('C','R1','EUR','ingredient','I2','g','100','10000','200','100','',''),('D','R2','USD','recipe','','','','','','','1','100'),('E','R2','USD','ingredient','I1','g','100','10000','','100','','')]
    def invalid():
        b=example[1]
        return [[b,b],[b[:7]+('0',)+b[8:]],[b[:8]+('-1',)+b[9:]],[b[:9]+('0',)+b[10:]],[b[:9]+('3',)+b[10:]],[example[0],('Z',)+example[0][1:]]]
    def data(n,seed):
        rng=random.Random(seed);rows=[]
        for i in range(n):
            k=f'R{i}';c=rng.choice(('EUR','JPY','USD'))
            if i%17:rows.append((k+'H',k,c,'recipe','','','','','','',str(rng.randint(1,100)),str(rng.randint(0,2000))))
            for j in range(rng.randint(0,12)):
                rows.append((f'{k}I{j}',k,c,'ingredient',f'I{j}','g',str(rng.randint(1,10000)),str(rng.randint(1,10000)),'' if i%19==0 else str(rng.randint(0,10000)),str(rng.choice((1,10,100,1000,10000))),'',''))
        rng.shuffle(rows);return rows
    rows=data(500,186);expected=oracle(rows);bulk=data(3000,187)
    def table(items):return [RECIPE_COST_COLUMNS.split(',')]+[[str(v) for v in row] for row in items]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);app=root/'app.py';app.write_text(source(definition[0],definition[1],definition[4]),encoding='utf8')
        def run(items,name,valid=True):
            inp=root/(name+'.csv');out=root/(name+'-result.csv')
            with inp.open('w',encoding='utf8',newline='') as f:csv.writer(f).writerows([RECIPE_COST_HEADER.split(',')]+items)
            before=hashlib.sha256(inp.read_bytes()).hexdigest()
            proc=subprocess.run([sys.executable,'-I',str(app),str(inp),str(out)],cwd=root,timeout=30,capture_output=True)
            if hashlib.sha256(inp.read_bytes()).hexdigest()!=before:raise ValueError('input modified')
            if not valid:
                if proc.returncode==0 or out.exists():raise ValueError('invalid channel data accepted')
                return None
            if proc.returncode or not out.is_file():raise ValueError('independent channel execution failed')
            with out.open(encoding='utf8',newline='') as f:return list(csv.reader(f))
        for items,want,name in ((rows,expected,'random'),(list(reversed(rows)),expected,'reverse'),(example,oracle(example),'fixture'),(bulk,oracle(bulk),'stress'),([],[],'empty')):
            if run(items,name)!=table(want):raise ValueError('channel contribution oracle mismatch: '+name)
        for i,bad in enumerate(invalid()):run(bad,f'bad{i}',False)
    fingerprint=hashlib.sha256(json.dumps(table(expected),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    return {'validator':RECIPE_COST_VALIDATOR_VERSION,'code_sha256':digest_source(definition),'fingerprint':fingerprint,'cases':506,'valid_cases':500,'rows':len(rows),'output_rows':len(expected),'stress_rows':len(bulk)}
