"""Compile bounded declarative business rules; never execute model-supplied code."""
import re,operator
OPS={"gt":operator.gt,"lt":operator.lt,"ge":operator.ge,"le":operator.le,"eq":operator.eq}
def compile_rule(spec):
    fields=[spec[k] for k in ("identifier","actual","threshold")]
    if len(set(fields))!=3 or any(not re.fullmatch(r"[a-z][a-z0-9_]{0,40}",f) for f in fields):
        raise ValueError("invalid fields")
    op=spec["operator"]
    if op not in OPS:raise ValueError("unsupported operator")
    symbol={"gt":">","lt":"<","ge":">=","le":"<=","eq":"=="}[op]
    key,a,b=fields
    if key in ("observed","threshold"):raise ValueError("reserved output field")
    body=f"""for r in rows:
    actual=integer(r[{a!r}])
    threshold=integer(r[{b!r}])
    if actual {symbol} threshold:out.append([r[{key!r}],actual,threshold])
"""
    cases=[(0,0),(1,0),(0,1),(5,5),(100,99),(99,100)]
    fixture="".join(f"T{i},{x},{y}\n" for i,(x,y) in enumerate(cases))
    expected=[[f"T{i}",str(x),str(y)] for i,(x,y) in enumerate(cases) if OPS[op](x,y)]
    return ",".join(fields),f"{key},observed,threshold",fixture,expected,body

def compile_aggregate(spec):
    """Group, sum, compare and emit exceptions from a validated contract."""
    fields=[spec[k] for k in ("identifier","actual","threshold")]
    if len(set(fields))!=3 or any(not re.fullmatch(r"[a-z][a-z0-9_]{0,40}",f) for f in fields):
        raise ValueError("invalid fields")
    key,a,b=fields
    if key in ("total","limit","excess"):raise ValueError("reserved output field")
    body=f"""groups={{}}
for r in rows:
    key=r[{key!r}]
    value=integer(r[{a!r}])
    limit=integer(r[{b!r}])
    total,old=groups.get(key,(0,limit))
    if old!=limit:raise ValueError("inconsistent group limit")
    groups[key]=(total+value,limit)
for key,(total,limit) in sorted(groups.items()):
    if total>limit:out.append([key,total,limit,total-limit])
"""
    return ",".join(fields),f"{key},total,limit,excess","A,4,5\nA,3,5\nB,2,2\nC,0,1\n",[["A","7","5","2"]],body

def compile_integrity(spec):
    """Combine completeness, uniqueness and arithmetic reconciliation."""
    fields=[spec[k] for k in ("identifier","required","quantity","unit","declared")]
    if len(set(fields))!=5 or any(not re.fullmatch(r"[a-z][a-z0-9_]{0,40}",f) for f in fields):
        raise ValueError("invalid fields")
    key,required,quantity,unit,declared=fields
    if key in ("issue","expected","declared"):raise ValueError("reserved output")
    body=f"""seen=set()
for r in rows:
    key=r[{key!r}].strip()
    expected=integer(r[{quantity!r}])*integer(r[{unit!r}])
    declared=integer(r[{declared!r}])
    if not key:out.append([key,"missing_identifier",expected,declared])
    elif key in seen:out.append([key,"duplicate_identifier",expected,declared])
    seen.add(key)
    if not r[{required!r}].strip():out.append([key,"missing_required",expected,declared])
    if expected!=declared:out.append([key,"amount_mismatch",expected,declared])
"""
    return ",".join(fields),f"{key},issue,expected,declared","A,OK,2,100,200\nB,,3,100,250\nA,OK,1,100,100\n",[
        ["B","missing_required","300","250"],["B","amount_mismatch","300","250"],["A","duplicate_identifier","100","100"]],body

def compile_allocation(spec):
    """Allocate limited stock to prioritized requests in stable input order."""
    fields=[spec[k] for k in ("identifier","resource","available","requested","priority")]
    if len(set(fields))!=5 or any(not isinstance(f,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,40}",f) for f in fields):
        raise ValueError("invalid fields")
    key,resource,available,requested,priority=fields
    if key in ("allocated","shortage","remaining"):raise ValueError("reserved output")
    body=f"""stock={{}}
requests=[]
seen=set()
for r in rows:
    key=r[{key!r}].strip()
    resource=r[{resource!r}].strip()
    if not key or not resource or key in seen:raise ValueError("invalid request identifier")
    seen.add(key)
    available=integer(r[{available!r}])
    if resource in stock and stock[resource]!=available:raise ValueError("inconsistent stock")
    stock[resource]=available
    requests.append((integer(r[{priority!r}]),key,resource,integer(r[{requested!r}])))
for priority,key,resource,requested in sorted(requests,key=lambda x:x[0]):
    allocated=min(stock[resource],requested)
    stock[resource]-=allocated
    out.append([key,allocated,requested-allocated,stock[resource]])
"""
    return ",".join(fields),f"{key},allocated,shortage,remaining","A,X,10,8,2\nB,X,10,5,1\nC,Y,0,3,1\nD,Z,9,2,1\n",[["B","5","0","5"],["C","0","3","0"],["D","2","0","7"],["A","5","3","0"]],body

# Each canonical pipeline has a genuinely different transformation or output.
# Thresholds and labels are input data, not separate products.
PIPELINE_ORDER=("unique","aggregate","share","alert","rank")
PIPELINE_LABELS={"unique":"déduplication contrôlée","aggregate":"agrégation par groupe",
                 "share":"part du total","alert":"alertes de dépassement","rank":"classement"}

def pipeline_stages(spec):
    stages=spec["stages"]
    if not isinstance(stages,list) or any(type(s) is not str or s not in PIPELINE_ORDER for s in stages):
        raise ValueError("invalid pipeline stages")
    if stages!=[s for s in PIPELINE_ORDER if s in stages] or "aggregate" not in stages:
        raise ValueError("noncanonical or duplicate stages")
    if not any(s in stages for s in ("unique","share","rank")):
        raise ValueError("simple aggregate is already supported")
    return stages

def pipeline_reference(stages,rows):
    """Independent small-data oracle; not part of generated executable."""
    from collections import defaultdict
    from fractions import Fraction
    if "unique" in stages:
        by_id=defaultdict(set)
        for row in rows:by_id[row[0]].add(tuple(row))
        if any(len(v)!=1 for v in by_id.values()):raise ValueError("conflicting duplicate")
        rows=[next(iter(v)) for v in by_id.values()]
    groups=defaultdict(list)
    for record,group,value,limit in rows:
        groups[group].append((int(value),int(limit)))
    result=[]
    overall=sum(v for group in groups.values() for v,_ in group)
    for group,values in groups.items():
        limits={l for _,l in values}
        if len(limits)!=1:raise ValueError("inconsistent group limit")
        total=sum(v for v,_ in values)
        limit=next(iter(limits))
        if "alert" in stages and total<=limit:continue
        row=[group,total,len(values),min(v for v,_ in values),max(v for v,_ in values),limit]
        if "share" in stages:row.append(int(Fraction(total*10000,overall)) if overall else 0)
        if "alert" in stages:row.append(total-limit)
        result.append(row)
    result.sort(key=(lambda row:(-row[1],row[0])) if "rank" in stages else (lambda row:row[0]))
    if "rank" in stages:
        for i,row in enumerate(result,1):row.append(i)
    return [[str(v) for v in row] for row in result]

def compile_pipeline(spec):
    """Compose deterministic, bounded CSV operations selected from a closed grammar."""
    stages=pipeline_stages(spec)
    header="record_id,group_id,value,limit"
    columns="group_id,total,count,minimum,maximum,limit"
    if "share" in stages:columns+=",share_bps"
    if "alert" in stages:columns+=",excess"
    if "rank" in stages:columns+=",rank"
    fixture_rows=[("R1","A",4,5),("R1","A",4,5),("R2","A",3,5),
                  ("R3","B",5,5),("R4","C",0,0),("R5","D",7,2),
                  ("R6","E",1,9),("R7","F",7,2)]
    fixture="".join(",".join(map(str,row))+"\n" for row in fixture_rows)
    body="""groups={}
seen={}
for r in rows:
    record,group=r["record_id"].strip(),r["group_id"].strip()
    value,limit=integer(r["value"]),integer(r["limit"])
    if not record or not group:raise ValueError("missing identifier")
"""
    if "unique" in stages:
        body+="""    current=(group,value,limit)
    if record in seen:
        if seen[record]!=current:raise ValueError("conflicting duplicate")
        continue
    seen[record]=current
"""
    body+="""    total,count,low,high,old=groups.get(group,(0,0,value,value,limit))
    if old!=limit:raise ValueError("inconsistent group limit")
    groups[group]=(total+value,count+1,min(low,value),max(high,value),limit)
overall=sum(v[0] for v in groups.values())
results=[]
for group,(total,count,low,high,limit) in groups.items():
"""
    if "alert" in stages:body+="    if total<=limit:continue\n"
    body+="    result=[group,total,count,low,high,limit]\n"
    if "share" in stages:body+="    result.append(total*10000//overall if overall else 0)\n"
    if "alert" in stages:body+="    result.append(total-limit)\n"
    body+="    results.append(result)\n"
    if "rank" in stages:
        body+="""results.sort(key=lambda row:(-row[1],row[0]))
for index,result in enumerate(results,1):out.append(result+[index])
"""
    else:body+="out.extend(sorted(results,key=lambda row:row[0]))\n"
    return header,columns,fixture,pipeline_reference(stages,fixture_rows),body


# Canonical row audits: each selected check has an independent typed input.
# Values, thresholds and reference labels are data, never product identifiers.
AUDIT_CHECKS=("required","numeric_range","date_order","reference_match","unique")
AUDIT_LABELS={"required":"champ obligatoire","numeric_range":"intervalle numérique","date_order":"chronologie","reference_match":"concordance des références","unique":"identifiant unique"}
def audit_checks(spec):
    checks=spec["checks"]
    if not isinstance(checks,list) or not 2<=len(checks)<=len(AUDIT_CHECKS) or any(type(c) is not str or c not in AUDIT_CHECKS for c in checks):
        raise ValueError("invalid audit checks")
    if checks!=[c for c in AUDIT_CHECKS if c in checks]:raise ValueError("noncanonical or duplicate checks")
    return checks

def compile_audit(spec):
    """Compose independent validation steps into a consolidated issue register."""
    import csv,io
    checks=audit_checks(spec)
    fields=["record_id"]
    columns={"required":["required_value"],"numeric_range":["value","minimum","maximum"],"date_order":["start_date","end_date"],"reference_match":["source_reference","target_reference"],"unique":[]}
    for check in checks:fields.extend(columns[check])
    cases=[
        ({"record_id":"A","required_value":"OK","value":"5","minimum":"2","maximum":"8","start_date":"2026-01-01","end_date":"2026-01-02","source_reference":"v1","target_reference":"v1"},[]),
        ({"record_id":"B","required_value":"","value":"9","minimum":"2","maximum":"8","start_date":"2026-01-03","end_date":"2026-01-02","source_reference":"v1","target_reference":"v2"},["required","numeric_range","date_order","reference_match"]),
        ({"record_id":"A","required_value":"OK","value":"2","minimum":"2","maximum":"8","start_date":"2026-01-01","end_date":"2026-01-01","source_reference":"v1","target_reference":"v1"},["unique"]),
        ({"record_id":"C","required_value":"OK","value":"1","minimum":"2","maximum":"8","start_date":"2026-01-01","end_date":"2026-01-02","source_reference":"","target_reference":"v1"},["numeric_range","reference_match"])]
    fixture=io.StringIO(newline="")
    writer=csv.writer(fixture,lineterminator="\n")
    expected=[]
    for row,issues in cases:
        writer.writerow([row[f] for f in fields])
        expected.extend([[row["record_id"],check] for check in checks if check in issues])
    body="""from datetime import date
seen=set()
for r in rows:
    record=r["record_id"].strip()
    if not record:raise ValueError("missing record identifier")
"""
    if "required" in checks:body+='    if not r["required_value"].strip():out.append([record,"required"])\n'
    if "numeric_range" in checks:body+='    value,low,high=(integer(r[k]) for k in ("value","minimum","maximum"))\n    if low>high:raise ValueError("inverted range")\n    if not low<=value<=high:out.append([record,"numeric_range"])\n'
    if "date_order" in checks:body+='    start,end=date.fromisoformat(r["start_date"]),date.fromisoformat(r["end_date"])\n    if end<start:out.append([record,"date_order"])\n'
    if "reference_match" in checks:body+='    a,b=r["source_reference"].strip(),r["target_reference"].strip()\n    if not a or not b or a!=b:out.append([record,"reference_match"])\n'
    if "unique" in checks:body+='    if record in seen:out.append([record,"unique"])\n    seen.add(record)\n'
    return ",".join(fields),"record_id,issue",fixture.getvalue(),expected,body


# Compare two independent data sources; missing records and ambiguity are explicit.
RECONCILE_CHECKS=("presence","amount","reference")
RECONCILE_LABELS={"presence":"présence des écritures","amount":"écarts de montants","reference":"écarts de références"}
def reconcile_checks(spec):
    checks=spec["checks"]
    if not isinstance(checks,list) or not checks or any(type(c) is not str or c not in RECONCILE_CHECKS for c in checks):
        raise ValueError("invalid reconciliation checks")
    if checks!=[c for c in RECONCILE_CHECKS if c in checks]:raise ValueError("noncanonical reconciliation")
    return checks

def compile_reconcile(spec):
    """Full outer comparison with ambiguity reporting, no arbitrary matching."""
    import csv,io
    checks=reconcile_checks(spec)
    fields=["side","record_id"]
    if "amount" in checks:fields.append("amount_cents")
    if "reference" in checks:fields.append("reference")
    rows=[("left","A",100,"v1"),("right","A",100,"v1"),
          ("left","B",200,"v1"),("right","B",190,"v2"),
          ("left","C",30,"v1"),("right","D",40,"v1"),
          ("left","E",1,"v1"),("left","E",2,"v2"),("right","E",1,"v1")]
    fixture=io.StringIO(newline="")
    writer=csv.writer(fixture,lineterminator="\n")
    for row in rows:
        writer.writerow([row[0],row[1]]+([row[2]] if "amount" in checks else [])+([row[3]] if "reference" in checks else []))
    expected=[]
    if "amount" in checks:expected.append(["B","amount_mismatch","200","190"])
    if "reference" in checks:expected.append(["B","reference_mismatch","v1","v2"])
    if "presence" in checks:expected.extend([["C","missing_right","1","0"],["D","missing_left","0","1"]])
    expected.append(["E","ambiguous_duplicate","2","1"])
    body="""from collections import defaultdict
groups=defaultdict(lambda:{"left":[],"right":[]})
for r in rows:
    side,key=r["side"].strip(),r["record_id"].strip()
    if side not in ("left","right") or not key:raise ValueError("invalid source or identifier")
"""
    if "amount" in checks:body+='    integer(r["amount_cents"])\n'
    if "reference" in checks:body+='    if not r["reference"].strip():raise ValueError("missing reference")\n'
    body+='''    groups[key][side].append(r)
for key,sides in sorted(groups.items()):
    left,right=sides["left"],sides["right"]
    if len(left)>1 or len(right)>1:
        out.append([key,"ambiguous_duplicate",len(left),len(right)])
        continue
    if not left or not right:
'''
    if "presence" in checks:body+='        out.append([key,"missing_right" if left else "missing_left",len(left),len(right)])\n'
    body+='        continue\n    a,b=left[0],right[0]\n'
    if "amount" in checks:body+='    if integer(a["amount_cents"])!=integer(b["amount_cents"]):out.append([key,"amount_mismatch",integer(a["amount_cents"]),integer(b["amount_cents"])])\n'
    if "reference" in checks:body+='    if a["reference"].strip()!=b["reference"].strip():out.append([key,"reference_mismatch",a["reference"].strip(),b["reference"].strip()])\n'
    return ",".join(fields),"record_id,issue,left_value,right_value",fixture.getvalue(),expected,body


# Capability grammar V1: novel arithmetic expressions, not arbitrary model code.
FORMULA_INPUTS=("a","b","c","d")
FORMULA_CONSTANTS=("0","1","100","10000")
FORMULA_OPERATORS=("add","sub","mul","floor_div","min","max")
FORMULA_BOUND=10**9
FORMULA_LABELS={"add":"addition","sub":"soustraction","mul":"multiplication","floor_div":"division entière","min":"minimum","max":"maximum"}

def formula_tree(spec):
    tokens=spec["expression"]
    if not isinstance(tokens,list) or not 5<=len(tokens)<=31 or any(type(t) is not str for t in tokens):
        raise ValueError("invalid expression")
    stack=[]
    for token in tokens:
        if token in FORMULA_INPUTS or token in FORMULA_CONSTANTS:stack.append(token)
        elif token in FORMULA_OPERATORS and len(stack)>=2:
            right,left=stack.pop(),stack.pop()
            if token in ("add","mul","min","max") and repr(left)>repr(right):left,right=right,left
            stack.append((token,left,right))
        else:raise ValueError("unknown token or incomplete expression")
    if len(stack)!=1:raise ValueError("unbalanced expression")
    used={t for t in tokens if t in FORMULA_INPUTS}
    if not 2<=len(used)<=4 or used!=set(FORMULA_INPUTS[:len(used)]):
        raise ValueError("use contiguous input roles a,b,c,d")
    return stack[0],FORMULA_INPUTS[:len(used)]

def canonical_formula(spec):
    tree,_=formula_tree(spec)
    def flatten(node):
        if isinstance(node,str):return [node]
        return flatten(node[1])+flatten(node[2])+[node[0]]
    return flatten(tree)

def compile_formula(spec):
    import csv,io,itertools
    tree,fields=formula_tree(spec)
    def render(node):
        if isinstance(node,str):return node
        op,left,right=node
        a,b=render(left),render(right)
        if op in ("min","max"):return op+"("+a+","+b+")"
        return "("+a+{"add":"+","sub":"-","mul":"*","floor_div":"//"}[op]+b+")"
    def calculate(node,values):
        if isinstance(node,str):return int(node) if node in FORMULA_CONSTANTS else values[node]
        op,left,right=node
        a,b=calculate(left,values),calculate(right,values)
        return {"add":operator.add,"sub":operator.sub,"mul":operator.mul,"floor_div":operator.floordiv,"min":min,"max":max}[op](a,b)
    fixture=io.StringIO(newline="")
    writer=csv.writer(fixture,lineterminator="\n")
    expected=[]
    for row in itertools.product((0,1,7,100),repeat=len(fields)):
        try:result=calculate(tree,dict(zip(fields,row)))
        except ZeroDivisionError:continue
        record="T"+str(len(expected))
        writer.writerow([record,*row])
        expected.append([record,str(result)])
        if len(expected)==8:break
    if not expected:raise ValueError("no valid fixture")
    body='seen=set()\nfor r in rows:\n    record=r["record_id"].strip()\n    if not record or record in seen:raise ValueError("invalid record identifier")\n    seen.add(record)\n'
    for field in fields:body+='    '+field+'=integer(r["'+field+'"])\n    if '+field+'>1000000000:raise ValueError("input above bound")\n'
    body+='    out.append([record,'+render(tree)+'])\n'
    return ",".join(("record_id",*fields)),"record_id,result",fixture.getvalue(),expected,body


# Dataset-level composition: map a learned calculation over rows, then reduce
# by group. The compiler only uses the same fixed arithmetic token grammar.
GROUP_REDUCTIONS=("sum","min","max","mean_floor")
GROUP_LABELS={"sum":"total","min":"minimum","max":"maximum","mean_floor":"moyenne entière"}

def compile_group_formula(spec):
    import csv,io
    reduction=spec["reduction"]
    if not isinstance(reduction,str) or reduction not in GROUP_REDUCTIONS:
        raise ValueError("invalid group reduction")
    h,_,fixture,expected,body=compile_formula(spec)
    fields=h.split(",")
    # Keep the original row validation and expression unchanged.
    expression_line=body.splitlines()[-1]
    if not expression_line.startswith("    out.append([record,") or not expression_line.endswith("])"):
        raise ValueError("incompatible trusted formula compiler")
    expression=expression_line[len("    out.append([record,"):-2]
    base_rows=list(csv.reader(io.StringIO(fixture)))
    example=io.StringIO(newline="")
    writer=csv.writer(example,lineterminator="\n")
    groups={}
    for index,(row,result) in enumerate(zip(base_rows,expected)):
        group="A" if index%3 else "B"
        writer.writerow([group,*row])
        groups.setdefault(group,[]).append(int(result[1]))
    reducers={"sum":sum,"min":min,"max":max,"mean_floor":lambda v:sum(v)//len(v)}
    expected=[[key,str(len(values)),str(reducers[reduction](values))] for key,values in sorted(groups.items())]
    body="if len(rows)>10000:raise ValueError('too many records')\ngroups={}\n"+body.rsplit(expression_line,1)[0]
    body+='    group=r["group_id"].strip()\n    if not group or len(group)>128:raise ValueError("invalid group")\n'
    body+='    value='+expression+'\n    groups.setdefault(group,[]).append(value)\n'
    body+='for group,values in sorted(groups.items()):\n    out.append([group,len(values),'+{
        "sum":"sum(values)","min":"min(values)","max":"max(values)","mean_floor":"sum(values)//len(values)"}[reduction]+'])\n'
    return ",".join(["group_id",*fields]),"group_id,count,result",example.getvalue(),expected,body


# Frequency distributions with explicit class boundaries are a distinct closed
# capability. Bounds and observations are customer data, not product identities.
HISTOGRAM_HEADER="kind,group_id,record_id,value"
HISTOGRAM_COLUMNS="group_id,lower_exclusive,upper_inclusive,count,cumulative_count"
HISTOGRAM_GUIDE=("Distribution exacte des fréquences par classes",
    "Par groupe de mesures homogènes et dans une unité constante, fournir des lignes bound (bornes supérieures entières, distinctes) puis des lignes observation (valeurs entières, identifiants uniques). "
    "Pour chaque groupe, classes [0, première borne], puis (borne précédente, borne suivante] et une dernière classe de dépassement. "
    "Une borne vide dans le résultat désigne une extrémité non applicable ; les classes vides restent présentes. "
    "Le cumul est un effectif, pas une densité ni une mesure de conformité. Maximum 1000 groupes, 100 bornes par groupe, 100000 lignes. "
    "Aucun échantillonnage, extrapolation, décision de conformité, ni action externe.")
def compile_histogram(spec):
    """Fixed frequency function; the model never supplies executable code."""
    if set(spec)-{"kind"} or spec.get("kind","histogram")!="histogram":
        raise ValueError("invalid histogram contract")
    fixture = "bound,A,,10\nbound,A,,20\nbound,A,,30\nobservation,A,X,0\nobservation,A,Y,10\nobservation,A,Z,21\nobservation,A,W,31\nbound,B,,5\n"
    expected=[["A","","10","2","2"],["A","10","20","0","2"],
              ["A","20","30","1","3"],["A","30","","1","4"],
              ["B","","5","0","0"],["B","5","","0","0"]]
    body = """import bisect, re, unicodedata
groups={}
seen=set()
if len(rows)>100000: raise ValueError("maximum 100000 rows")
for r in rows:
    if None in r or any(not isinstance(v,str) or len(v)>200 or any(ord(c)<32 or ord(c)==127 for c in v) for v in r.values()):
        raise ValueError("invalid histogram row")
    kind,g,rid,value=(r[k] for k in ("kind","group_id","record_id","value"))
    def valid_id(v):
        return bool(v and v==v.strip() and not unicodedata.normalize("NFKC",v).startswith(("=","+","-","@")))
    if not valid_id(g) or not re.fullmatch(r"[0-9]{1,13}",value) or int(value)>10**12:
        raise ValueError("invalid group or observation/bound")
    number=int(value)
    if g not in groups:
        if len(groups)>=1000: raise ValueError("maximum 1000 groups")
        groups[g]=[set(),[]]
    bounds,values=groups[g]
    if kind=="bound":
        if rid or number in bounds or len(bounds)>=100: raise ValueError("invalid or duplicate bound")
        bounds.add(number)
    elif kind=="observation":
        if not valid_id(rid) or (g,rid) in seen: raise ValueError("invalid or duplicate observation")
        seen.add((g,rid))
        values.append(number)
    else: raise ValueError("unknown row kind")
for g,(bounds,values) in sorted(groups.items()):
    if not bounds: raise ValueError("missing declared bounds")
    upper=sorted(bounds)
    counts=[0]*(len(upper)+1)
    for value in values:
        counts[bisect.bisect_left(upper,value)]+=1
    cumulative=0
    for i,count in enumerate(counts):
        cumulative+=count
        out.append([g,upper[i-1] if i else "",upper[i] if i<len(upper) else "",count,cumulative])"""
    return HISTOGRAM_HEADER,HISTOGRAM_COLUMNS,fixture,expected,body

SEQUENCE_HEADER="kind,group_id,index,expected_first,expected_last"
SEQUENCE_COLUMNS="group_id,issue,first_index,last_index,count"
SEQUENCE_TITLE="Contrôle des indices manquants dans les séries déclarées"
SEQUENCE_DESCRIPTION=("Repère les intervalles non observés dans une plage d’indices explicitement déclarée, les doublons et les observations hors plage, par groupe. "
    "Les indices manquants sont des écarts de numérotation à examiner, pas la preuve de documents absents ni d’une irrégularité. Le rapport reste local.")
SEQUENCE_GUIDE=(SEQUENCE_TITLE,SEQUENCE_DESCRIPTION+" Fournissez une ligne range par groupe, avec expected_first et expected_last inclusifs, puis les lignes observed avec index. "
    "Les autres valeurs doivent rester vides. Les intervalles contigus sont condensés ; count mesure leur longueur, les répétitions excédentaires pour duplicate_index ou les observations hors plage. "
    "Un groupe sans observation est accepté avec sa plage déclarée. Maximum 1 000 groupes, 100 000 lignes, indices de 0 à 10^12. Aucun fichier source modifié.")

def compile_sequence_gap(spec):
    if set(spec)-{"kind"} or spec.get("kind","sequence_gap")!="sequence_gap":
        raise ValueError("invalid sequence gap contract")
    fixture="range,A,,1,6\nobserved,A,1,,\nobserved,A,4,,\nobserved,A,4,,\nobserved,A,8,,\nrange,B,,2,3\n"
    expected=[["A","absent_expected_indices","2","3","2"],["A","absent_expected_indices","5","6","2"],
              ["A","duplicate_index","4","4","1"],["A","outside_expected_range","8","8","1"],
              ["B","absent_expected_indices","2","3","2"]]
    body="""import re,unicodedata
from collections import Counter
if len(rows)>100000: raise ValueError("maximum 100000 rows")
groups={}
def n(v):
    if not re.fullmatch(r"[0-9]{1,13}",v) or int(v)>10**12: raise ValueError("invalid index")
    return int(v)
for row in rows:
    if None in row or any(not isinstance(v,str) or len(v)>200 or any(ord(c)<32 or ord(c)==127 for c in v) for v in row.values()):raise ValueError("invalid row")
    kind,key,val,first,last=(row[k] for k in ("kind","group_id","index","expected_first","expected_last"))
    if not key or key!=key.strip() or unicodedata.normalize("NFKC",key).startswith(("=","+","-","@")):raise ValueError("invalid group")
    if key not in groups:
        if len(groups)>=1000:raise ValueError("maximum 1000 groups")
        groups[key]=[None,Counter()]
    group=groups[key]
    if kind=="range":
        if val or group[0] is not None:raise ValueError("invalid or duplicate range")
        lo,hi=n(first),n(last)
        if hi<lo:raise ValueError("reversed range")
        group[0]=(lo,hi)
    elif kind=="observed":
        if first or last:raise ValueError("unexpected bounds")
        group[1][n(val)]+=1
    else:raise ValueError("unknown row kind")
for key,(bounds,counts) in sorted(groups.items()):
    if bounds is None:raise ValueError("missing expected range")
    lo,hi=bounds
    cursor=lo
    for index,count in sorted(counts.items()):
        if index<lo or index>hi:out.append([key,"outside_expected_range",index,index,count])
        else:
            if index>cursor:out.append([key,"absent_expected_indices",cursor,index-1,index-cursor])
            cursor=index+1
        if count>1:out.append([key,"duplicate_index",index,index,count-1])
    if cursor<=hi:out.append([key,"absent_expected_indices",cursor,hi,hi-cursor+1])
out.sort()"""
    return SEQUENCE_HEADER,SEQUENCE_COLUMNS,fixture,expected,body
