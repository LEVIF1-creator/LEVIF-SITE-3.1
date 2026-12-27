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
