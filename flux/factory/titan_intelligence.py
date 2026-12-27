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


TERMINOLOGY_HEADER="kind,id,source_lang,target_lang,source,target"
TERMINOLOGY_COLUMNS="segment_id,term_id,source_occurrences,target_occurrences,status"
TERMINOLOGY_TITLE="Contrôle des termes d’un glossaire dans les traductions"
TERMINOLOGY_DESCRIPTION="Repère les termes déclarés d’un glossaire qui n’ont pas d’équivalent approuvé dans les segments traduits, compte les occurrences non chevauchantes et signale les écarts à relire. Aucun texte transmis ni traduit automatiquement."
TERMINOLOGY_GUIDE=(TERMINOLOGY_TITLE,TERMINOLOGY_DESCRIPTION+" Une ligne term par équivalent approuvé, id de concept réutilisable uniquement pour la même paire et la même expression source ; une ligne segment par identifiant unique. Langues explicites fr/en/de/es/it/pt/nl, source non vide, cible éventuellement vide. Correspondances exactes par tokens avec NFC et casse neutralisée, ponctuation conservée ; pas de flexion, synonymie implicite, segmentation linguistique ou certification de traduction. Alternatives qui se recouvrent comptées une fois par intervalle disjoint ; différence d’occurrences uniquement indicative. 200 caractères par cellule, 16 tokens par forme de glossaire, 10 000 formes et 100 000 lignes maximum, 200 000 résultats, 10 millions d’étapes de recherche ; fractionner les gros dossiers. Identifiants opaques, aucun secret ni texte confidentiel dans les exemples ; rapport uniquement identifiants et comptes. Les exports clients restent locaux.")
def compile_terminology(spec):
    if set(spec)-{"kind"} or spec.get("kind","terminology")!="terminology":raise ValueError("invalid terminology contract")
    return TERMINOLOGY_HEADER,TERMINOLOGY_COLUMNS,'term,T1,fr,en,café,coffee\nterm,T1,fr,en,café,coffee shop\nterm,T2,fr,en,carte bleue,credit card\nsegment,S1,fr,en,café carte bleue café,Coffee shop credit card\nsegment,S2,fr,en,cafétéria,coffee\nsegment,S3,fr,en,café,coffees\n',[['S1', 'T1', '2', '1', 'occurrence_review'], ['S1', 'T2', '1', '1', 'present'], ['S2', '', '0', '0', 'no_glossary_term'], ['S3', 'T1', '1', '0', 'missing_target']],'import re, unicodedata, collections\n\nLANGUAGES=frozenset((\'fr\',\'en\',\'de\',\'es\',\'it\',\'pt\',\'nl\'))\nTOKEN=re.compile(r\'\\w+|[^\\w\\s]\',re.UNICODE)\nIDENT=re.compile(r\'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\')\n\n\ndef tokens(value):\n    if not isinstance(value,str) or len(value)>200 or any(unicodedata.category(c).startswith(\'C\') for c in value):\n        raise ValueError(\'invalid text\')\n    return tuple(TOKEN.findall(unicodedata.normalize(\'NFC\',unicodedata.normalize(\'NFC\',value).casefold())))\n\n\ndef assess(rows):\n    if len(rows)>100000: raise ValueError(\'maximum 100000 rows\')\n    concepts={}; sources={}; segments={}; tries={}; forms=0; work=0\n    def insert(root, phrase, key):\n        for word in phrase:root=root.setdefault(word,{})\n        root.setdefault(None,set()).add(key)\n    def positions(root, words, relevant=None):\n        nonlocal work\n        found=collections.defaultdict(set)\n        for i in range(len(words)):\n            node=root\n            for j,word in enumerate(words[i:i+16],i+1):\n                work+=1\n                if work>10000000:raise ValueError(\'maximum matching work; split input by language or project\')\n                node=node.get(word)\n                if node is None:break\n                candidates=node.get(None,set())\n                if relevant is not None:candidates=candidates.intersection(relevant)\n                work+=len(candidates)\n                if work>10000000:raise ValueError(\'maximum matching work; split input by language or project\')\n                for key in candidates:found[key].add((i,j))\n        return found\n    def nonoverlap(intervals):\n        last=-1;count=0\n        for start,end in sorted(intervals,key=lambda x:(x[1],x[0])):\n            if start>=last:last=end;count+=1\n        return count\n    for row in rows:\n        kind,key,src_lang,dst_lang,src,dst=row\n        if not isinstance(key,str) or not IDENT.fullmatch(key):raise ValueError(\'invalid reference\')\n        if src_lang not in LANGUAGES or dst_lang not in LANGUAGES or src_lang==dst_lang:raise ValueError(\'unsupported explicit language pair\')\n        pair=(src_lang,dst_lang);a,b=tokens(src),tokens(dst)\n        if kind==\'term\':\n            forms+=1\n            if forms>10000 or not a or not b or max(len(a),len(b))>16 or not any(c.isalnum() for c in src) or not any(c.isalnum() for c in dst):raise ValueError(\'invalid glossary form\')\n            source,targets=concepts.setdefault((pair,key),(a,set()))\n            if source!=a or b in targets:raise ValueError(\'inconsistent or duplicate glossary form\')\n            owner=sources.setdefault((pair,a),key)\n            if owner!=key:raise ValueError(\'ambiguous glossary source\')\n            targets.add(b);s,t=tries.setdefault(pair,({},{}));insert(s,a,key);insert(t,b,key)\n        elif kind==\'segment\':\n            if key in segments or not a:raise ValueError(\'duplicate or empty source segment\')\n            segments[key]=(pair,a,b)\n        else:raise ValueError(\'invalid row kind\')\n    out=[]\n    for key,(pair,a,b) in sorted(segments.items()):\n        if pair not in tries:raise ValueError(\'glossary missing for segment language pair\')\n        s,t=tries[pair];matches=positions(s,a);target=positions(t,b,set(matches)) if matches else {}\n        if not matches:\n            out.append((key,\'\',0,0,\'no_glossary_term\'))\n        else:\n            for concept,starts in sorted(matches.items()):\n                n=nonoverlap(starts);m=nonoverlap(target.get(concept,()))\n                out.append((key,concept,n,m,\'missing_target\' if not m else \'present\' if n==m else \'occurrence_review\'))\n        if len(out)>200000:raise ValueError(\'maximum 200000 results\')\n    return out\n\nout.extend(assess([tuple(row[k] for k in ("kind","id","source_lang","target_lang","source","target")) for row in rows]))\n'


CAPACITY_ASSIGNMENT_HEADER="plan,kind,pool,lot,source_lang,target_lang,role,effort_units"
CAPACITY_ASSIGNMENT_COLUMNS="plan,kind,lot,pool,effort_units,remaining,status"
CAPACITY_ASSIGNMENT_TITLE="Planification exacte des lots selon capacités et habilitations déclarées"
CAPACITY_ASSIGNMENT_DESCRIPTION="Compare les répartitions de lots entiers entre pôles de service anonymes selon les couples de langues, habilitations et capacités déjà déclarés. Maximise les lots couverts, puis le volume couvert, et indique le reste à traiter. Aucune affectation réelle ni évaluation des personnes."
CAPACITY_ASSIGNMENT_GUIDE=(CAPACITY_ASSIGNMENT_TITLE,CAPACITY_ASSIGNMENT_DESCRIPTION+" Pour chaque plan indépendant, déclarer pool avec capacité en unités entières, eligible pour chaque couple de langues et rôle autorisé, lot avec besoin entier strictement positif. Les autres champs sont vides ; une seule unité de charge par plan. Maximum six pôles, douze lots, 120 habilitations par plan, 1000 plans, unités de 0 à 10 millions, identifiants opaques. Le logiciel maximise le nombre de lots entiers sans dépasser la capacité partagée, puis les unités couvertes ; égalités par identifiant de lot et pôle croissant, non affecté après les pôles. Aucun lot fractionné. remaining indique la capacité restante pour les pôles, le nombre de lots non couverts pour summary. Budget exact 200 000 états par plan et 2 millions au total ; fractionner les plans indépendants si le calcul dépasse. Il s’agit exclusivement d’une simulation de capacités de service agrégées déclarées, sans données personnelles, classement de travailleurs, décision d’emploi, validation d’habilitation, changement d’horaire, réservation, envoi ni modification de système. Les responsables humains valident les hypothèses et décisions.")
def compile_capacity_assignment(spec):
    if set(spec)-{"kind"} or spec.get("kind","capacity_assignment")!="capacity_assignment":raise ValueError("invalid capacity assignment contract")
    return CAPACITY_ASSIGNMENT_HEADER,CAPACITY_ASSIGNMENT_COLUMNS,'P,pool,A,,,,,5\nP,pool,B,,,,,5\nP,eligible,A,,fr,en,review,\nP,eligible,A,,fr,de,review,\nP,eligible,B,,fr,en,review,\nP,lot,,L1,fr,en,review,5\nP,lot,,L2,fr,de,review,5\nP,lot,,L3,fr,it,review,1\n',[['P', 'lot', 'L1', 'B', '5', '', 'proposed_whole_lot'], ['P', 'lot', 'L2', 'A', '5', '', 'proposed_whole_lot'], ['P', 'lot', 'L3', '', '1', '', 'no_declared_eligibility'], ['P', 'pool', '', 'A', '5', '0', 'capacity_remaining'], ['P', 'pool', '', 'B', '5', '0', 'capacity_remaining'], ['P', 'summary', '', '', '10', '1', 'some_lots_uncovered']],'from functools import lru_cache\nimport re\nID=re.compile(r\'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\')\nLANG=re.compile(r\'[a-z]{2}(?:-[A-Z]{2})?\')\n\ndef solve(rows):\n    groups={};work=0\n    if len(rows)>100000:raise ValueError("input bound")\n    for plan,kind,pool,lot,src,dst,role,amount in rows:\n        if kind in ("pool","lot"):\n            if not isinstance(amount,str) or not re.fullmatch(r"[0-9]{1,8}",amount):raise ValueError("invalid effort")\n            amount=int(amount)\n        if not ID.fullmatch(plan):raise ValueError(\'invalid plan\')\n        cap,elig,tasks=groups.setdefault(plan,({},set(),{}))\n        if len(groups)>1000:raise ValueError(\'input bound\')\n        if kind==\'pool\':\n            if not ID.fullmatch(pool) or pool in cap or any((lot,src,dst,role)) or type(amount) is not int or not 0<=amount<=10**7:raise ValueError(\'invalid pool\')\n            cap[pool]=amount\n        elif kind in (\'eligible\',\'lot\'):\n            if not LANG.fullmatch(src) or not LANG.fullmatch(dst) or src==dst or not ID.fullmatch(role):raise ValueError(\'invalid declared capability\')\n            capability=(src,dst,role)\n            if kind==\'eligible\':\n                k=(pool,capability)\n                if not ID.fullmatch(pool) or lot or amount!=\'\' or k in elig:raise ValueError(\'invalid eligibility\')\n                elig.add(k)\n            else:\n                if pool or not ID.fullmatch(lot) or lot in tasks or type(amount) is not int or not 1<=amount<=10**7:raise ValueError(\'invalid lot\')\n                tasks[lot]=(capability,amount)\n        else:raise ValueError(\'unknown row\')\n    result=[]\n    for plan,(cap,elig,tasks) in sorted(groups.items()):\n        if not cap or not tasks or len(cap)>6 or len(tasks)>12 or len(elig)>120 or any(p not in cap for p,_ in elig):raise ValueError(\'plan bounds\')\n        pools=sorted(cap);lots=sorted(tasks);m=len(pools);used_work=0\n        options=[[i for i,p in enumerate(pools) if (p,tasks[k][0]) in elig] for k in lots]\n        @lru_cache(None)\n        def go(i,rest):\n            nonlocal work,used_work\n            work+=1;used_work+=1\n            if work>2000000 or used_work>200000:raise ValueError(\'exact state limit; split plan\')\n            if i==len(lots):return (0,0,())\n            q=tasks[lots[i]][1];best=None\n            for j in (*options[i],m):\n                if j!=m and q>rest[j]:continue\n                left=list(rest)\n                if j!=m:left[j]-=q\n                count,total,tail=go(i+1,tuple(left));candidate=(count+(j!=m),total+(q if j!=m else 0),(j,)+tail)\n                if best is None or candidate[:2]>best[:2] or (candidate[:2]==best[:2] and candidate[2]<best[2]):best=candidate\n            return best\n        count,total,choices=go(0,tuple(cap[p] for p in pools));left=dict(cap)\n        for k,j,eligible in zip(lots,choices,options):\n            q=tasks[k][1]\n            if j==m:result.append((plan,\'lot\',k,\'\',q,\'\',\'uncovered_capacity\' if eligible else \'no_declared_eligibility\'))\n            else:\n                p=pools[j];left[p]-=q;result.append((plan,\'lot\',k,p,q,\'\',\'proposed_whole_lot\'))\n        for p in pools:result.append((plan,\'pool\',\'\',p,cap[p]-left[p],left[p],\'capacity_remaining\'))\n        result.append((plan,\'summary\',\'\',\'\',total,len(lots)-count,\'all_lots_covered\' if count==len(lots) else \'some_lots_uncovered\'))\n        go.cache_clear()\n    return result\n\nout.extend(solve([tuple(r[k] for k in ("plan","kind","pool","lot","source_lang","target_lang","role","effort_units")) for r in rows]))\n'


ERROR_BUDGET_HEADER="kind,service,start_minute,end_minute,target_ppm"
ERROR_BUDGET_COLUMNS="service,window_minutes,observed_minutes,failure_minutes,unknown_minutes,budget_num,budget_den,best_remaining_num,best_remaining_den,worst_remaining_num,worst_remaining_den,observed_burn_num,observed_burn_den,status"
ERROR_BUDGET_TITLE="Budget d’erreurs et disponibilité observée des services"
ERROR_BUDGET_DESCRIPTION="Compare les minutes d’indisponibilité observées au budget d’erreurs déduit d’un objectif déclaré. Évite de compter deux fois les incidents superposés et distingue les périodes non observées des périodes sans incident."
ERROR_BUDGET_GUIDE=(ERROR_BUDGET_TITLE,ERROR_BUDGET_DESCRIPTION+" Pour chaque service opaque, une ligne window définit une fenêtre de minutes entières [début, fin[ et un objectif en millionièmes (990000 = 99 %). Déclarer les périodes réellement observées avec observed et les périodes d’échec avec failure. Les colonnes target_ppm sont vides hors window. Les échecs doivent être couverts par des périodes observées. Les intervalles superposés sont unifiés. budget représente la durée totale multipliée par la part d’erreur autorisée. best_remaining et worst_remaining encadrent le solde d’après les minutes non observées; observed_burn compare le taux d’échec observé au taux d’erreur autorisé (vide si couverture nulle ou objectif 100 %). Tous les résultats fractionnaires sont exprimés sans arrondi en numérateur et dénominateur, en minutes sauf observed_burn, qui est un rapport. Les statuts breached, at_limit, within_budget, within_even_if_unknown et insufficient_observation indiquent respectivement dépassement certain, limite atteinte avec couverture complète, respect avec couverture complète, respect certain malgré données manquantes, ou couverture insuffisante. Maximum 1000 fenêtres de 366 jours et 100000 lignes, indices de minutes de 0 à 10^12. Aucun contrôle en direct, mesure automatique, alerte, action ni garantie de disponibilité; vérifiez les données et le périmètre avant utilisation.")
def compile_error_budget(spec):
    if set(spec)-{"kind"} or spec.get("kind","error_budget")!="error_budget":raise ValueError("invalid error budget contract")
    return ERROR_BUDGET_HEADER,ERROR_BUDGET_COLUMNS,'window,A,0,100,990000\nobserved,A,0,50,\nobserved,A,50,100,\nfailure,A,10,11,\nfailure,A,10,11,\nwindow,B,0,100,990000\nobserved,B,0,99,\nwindow,C,0,100,1000000\nobserved,C,0,100,\nfailure,C,5,6,\nwindow,D,0,100,990000\nobserved,D,0,95,\n',[['A', '100', '100', '1', '0', '1', '1', '0', '1', '0', '1', '1', '1', 'at_limit'], ['B', '100', '99', '0', '1', '1', '1', '1', '1', '0', '1', '0', '1', 'within_even_if_unknown'], ['C', '100', '100', '1', '0', '0', '1', '-1', '1', '-1', '1', '', '', 'breached'], ['D', '100', '95', '0', '5', '1', '1', '1', '1', '-4', '1', '0', '1', 'insufficient_observation']],'from fractions import Fraction\nimport re\nID=re.compile(r\'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\')\nM=1000000\n\ndef assess(rows):\n    groups={};total=0\n    if len(rows)>100000:raise ValueError(\'input bound\')\n    for kind,key,start,end,target in rows:\n        if not ID.fullmatch(key) or type(start) is not int or type(end) is not int or not 0<=start<end<=10**12:raise ValueError(\'invalid interval\')\n        g=groups.setdefault(key,[None,[],[]]);total+=1\n        if len(groups)>1000:raise ValueError(\'too many groups\')\n        if kind==\'window\':\n            if g[0] is not None or not type(target) is int or not 0<=target<=M or end-start>527040:raise ValueError(\'invalid or duplicate window\')\n            g[0]=(start,end,target)\n        elif kind in (\'observed\',\'failure\'):\n            if target!=\'\':raise ValueError(\'unexpected target\')\n            g[1 if kind==\'observed\' else 2].append((start,end))\n        else:raise ValueError(\'unknown row\')\n    def union(intervals,a,b):\n        out=[]\n        for start,end in sorted(intervals):\n            if not a<=start<end<=b:raise ValueError(\'interval outside window\')\n            if out and start<=out[-1][1]:out[-1]=(out[-1][0],max(out[-1][1],end))\n            else:out.append((start,end))\n        return out\n    def size(ranges):return sum(b-a for a,b in ranges)\n    def pair(f):return (f.numerator,f.denominator)\n    result=[]\n    for key,(config,coverage,failures) in sorted(groups.items()):\n        if config is None:raise ValueError(\'missing window\')\n        a,b,target=config;observed=union(coverage,a,b);bad=union(failures,a,b);j=0\n        for x,y in bad:\n            while j<len(observed) and observed[j][1]<=x:j+=1\n            if j==len(observed) or observed[j][0]>x or observed[j][1]<y:raise ValueError(\'failure outside observed coverage\')\n        duration=b-a;covered=size(observed);failed=size(bad);unknown=duration-covered;budget=Fraction(duration*(M-target),M);best=budget-failed;worst=best-unknown\n        burn=pair(Fraction(failed*M,covered*(M-target))) if covered and target<M else (\'\',\'\')\n        status=(\'breached\' if best<0 else \'at_limit\' if not unknown and best==0 else \'within_budget\' if not unknown else \'within_even_if_unknown\' if worst>=0 else \'insufficient_observation\')\n        result.append((key,duration,covered,failed,unknown,*pair(budget),*pair(best),*pair(worst),*burn,status))\n    return result\n\ndef integer(v):\n    if not isinstance(v,str) or not re.fullmatch(r"[0-9]{1,13}",v):raise ValueError("invalid integer")\n    return int(v)\nout.extend(assess([(r["kind"],r["service"],integer(r["start_minute"]),integer(r["end_minute"]),integer(r["target_ppm"]) if r["kind"]=="window" else r["target_ppm"]) for r in rows]))\n'


RESTORE_EVIDENCE_HEADER="kind,backup_id,scope,minute,report_id,outcome"
RESTORE_EVIDENCE_COLUMNS="kind,backup_id,scope,report_id,latest_or_report_minute,matching_reports,positive_reports,last_positive_minute,status"
RESTORE_EVIDENCE_TITLE="Rapprochement des sauvegardes et recettes de restauration"
RESTORE_EVIDENCE_DESCRIPTION="Rapproche le registre des sauvegardes et les comptes rendus de restauration déclarés. Repère les sauvegardes sans preuve positive correspondante, les rapports hors périmètre et les résultats plus récents négatifs ou contradictoires."
RESTORE_EVIDENCE_GUIDE=(RESTORE_EVIDENCE_TITLE,RESTORE_EVIDENCE_DESCRIPTION+" Pour chaque sauvegarde, une ligne backup avec identifiant opaque unique, périmètre opaque et minute de création déclarée; report_id et outcome vides. Une ligne report par compte rendu, avec identifiant de sauvegarde, même périmètre et minute de test déclarée, identifiant de rapport unique et résultat positive, negative ou incomplete. Toutes les minutes sont sur le même repère. Les rapports sans sauvegarde, hors périmètre ou antérieurs à la création produisent une ligne report d’anomalie, jamais une preuve. Les lignes backup indiquent le nombre de rapports correspondants, positifs, la date du dernier positif et le statut du dernier résultat. Un résultat récent négatif ou incomplet n’est pas masqué par un ancien positif; des résultats contradictoires à la même minute sont signalés. Aucun accès aux archives, aucune restauration réelle, aucune lecture de données, aucune décision de conformité ni certification. Les résultats décrivent les comptes rendus déclarés, dont le contenu et l’intégrité restent à vérifier par le responsable. Limite 100000 lignes, minutes entières de 0 à 10^12, identifiants de 1 à 64 caractères.")
def compile_restore_evidence(spec):
    if set(spec)-{"kind"} or spec.get("kind","restore_evidence")!="restore_evidence":raise ValueError("invalid restore evidence contract")
    return RESTORE_EVIDENCE_HEADER,RESTORE_EVIDENCE_COLUMNS,'backup,B1,S,10,,\nbackup,B2,T,20,,\nbackup,B3,U,0,,\nreport,B1,S,11,R1,positive\nreport,B1,S,12,R2,negative\nreport,B2,X,22,R3,positive\nreport,B2,T,19,R4,positive\nreport,B3,U,3,R5,positive\nreport,B3,U,3,R6,negative\nreport,M,S,6,R7,positive\n',[['backup', 'B1', 'S', '', '12', '2', '1', '11', 'latest_declared_negative'], ['backup', 'B2', 'T', '', '', '0', '0', '', 'no_matching_report'], ['backup', 'B3', 'U', '', '3', '2', '1', '3', 'conflicting_latest_reports'], ['report', 'B2', 'X', 'R3', '22', '', '', '', 'scope_mismatch'], ['report', 'B2', 'T', 'R4', '19', '', '', '', 'before_backup'], ['report', 'M', 'S', 'R7', '6', '', '', '', 'unknown_backup']],'import re\nID=re.compile(r\'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\')\n\ndef check(rows):\n    if len(rows)>100000: raise ValueError(\'input bound\')\n    backups={};reports={}\n    for kind,backup,scope,minute,report,outcome in rows:\n        if not ID.fullmatch(backup) or not ID.fullmatch(scope) or type(minute) is not int or not 0<=minute<=10**12: raise ValueError(\'invalid identifiers or minute\')\n        if kind==\'backup\':\n            if report or outcome or backup in backups: raise ValueError(\'invalid or duplicate backup\')\n            backups[backup]=(scope,minute)\n        elif kind==\'report\':\n            if not ID.fullmatch(report) or report in reports or outcome not in (\'positive\',\'negative\',\'incomplete\'):raise ValueError(\'invalid or duplicate report\')\n            reports[report]=(backup,scope,minute,outcome)\n        else: raise ValueError(\'invalid kind\')\n    evidence={k:[] for k in backups};issues=[]\n    for report,(backup,scope,minute,outcome) in sorted(reports.items()):\n        ref=backups.get(backup)\n        if ref is None: reason=\'unknown_backup\'\n        elif ref[0]!=scope: reason=\'scope_mismatch\'\n        elif minute<ref[1]: reason=\'before_backup\'\n        else:\n            evidence[backup].append((minute,outcome));continue\n        issues.append((\'report\',backup,scope,report,minute,\'\',\'\',\'\',reason))\n    out=[]\n    for backup,(scope,minute) in sorted(backups.items()):\n        valid=evidence[backup];positive=[t for t,o in valid if o==\'positive\'];last=max((t for t,o in valid),default=None)\n        if last is None: status=\'no_matching_report\'\n        else:\n            latest={o for t,o in valid if t==last}\n            status=\'conflicting_latest_reports\' if len(latest)>1 else {\'positive\':\'latest_declared_positive\',\'negative\':\'latest_declared_negative\',\'incomplete\':\'latest_declared_incomplete\'}[next(iter(latest))]\n        out.append((\'backup\',backup,scope,\'\',last if last is not None else \'\',len(valid),len(positive),max(positive,default=\'\'),status))\n    return out+issues\n\ndef integer(v):\n    if not isinstance(v,str) or not re.fullmatch(r"[0-9]{1,13}",v):raise ValueError("invalid integer")\n    return int(v)\nout.extend(check([(r["kind"],r["backup_id"],r["scope"],integer(r["minute"]),r["report_id"],r["outcome"]) for r in rows]))\n'


TICKET_CLASSIFIER_HEADER="kind,ticket_id,category,text"
TICKET_CLASSIFIER_COLUMNS="kind,ticket_id,expected,suggested,known_tokens,total_tokens,status,test_count,covered,correct,baseline_correct"
TICKET_CLASSIFIER_TITLE="Tri local des tickets d’affichage, de stocks et de documentation"
TICKET_CLASSIFIER_DESCRIPTION="Apprend à partir de tickets d’exemple étiquetés pour suggérer une catégorie à de nouveaux tickets. Signale les cas ambigus ou insuffisamment connus et mesure les résultats sur des exemples de test indépendants."
TICKET_CLASSIFIER_GUIDE=(TICKET_CLASSIFIER_TITLE,TICKET_CLASSIFIER_DESCRIPTION+" Le CSV contient quatre colonnes : kind (train, test ou predict), ticket_id (identifiant opaque unique), category (affichage, stocks, documentation pour train et test ; vide pour predict), text (texte local anonymisé, 200 caractères et 64 mots normalisés maximum). Prévoir au moins deux exemples d’entraînement distincts par catégorie et des exemples de test distincts, isolés avant entraînement. Le classificateur bayésien multinomial local compare des scores exacts avec lissage de Laplace ; il ne suggère une catégorie que si au moins deux mots connus couvrent au moins la moitié des mots et si le meilleur score vaut deux fois le suivant ou plus. Ce ratio n’est pas une probabilité de réussite. Les cas douteux restent à vérifier manuellement. Les métriques de test donnent effectif, suggestions, exactitudes et référence majoritaire sur le même lot ; aucune précision réelle n’est revendiquée sans données client. Aucun accès aux tickets externes, aucune donnée personnelle requise, aucune décision ni action automatique. Limites : 100000 lignes, vocabulaire de 40000 mots, identifiants de 1 à 64 caractères ; doublons d’exemples ou fuite exacte entre entraînement et test refusés. Aucun texte de ticket dans le résultat.")
def compile_ticket_classifier(spec):
    if set(spec)-{"kind"} or spec.get("kind","ticket_classifier")!="ticket_classifier":raise ValueError("invalid ticket classifier contract")
    return TICKET_CLASSIFIER_HEADER,TICKET_CLASSIFIER_COLUMNS,'train,A1,affichage,écran image panneau\ntrain,A2,affichage,écran couleur image\ntrain,D1,documentation,document manuel notice\ntrain,D2,documentation,manuel version document\ntrain,S1,stocks,stock rayon quantité\ntrain,S2,stocks,stock livraison rayon\ntest,T1,affichage,écran panneau couleur\ntest,T2,stocks,stock quantité livraison\ntest,T3,documentation,manuel notice version\npredict,P1,,stock stock livraison\npredict,P2,,monde inconnu\npredict,P3,,écran stock\n',[['predict', 'P1', '', 'stocks', '3', '3', 'suggestion', '', '', '', ''], ['predict', 'P2', '', '', '0', '2', 'insufficient_known_words', '', '', '', ''], ['predict', 'P3', '', '', '2', '2', 'ambiguous_review', '', '', '', ''], ['test', 'T1', 'affichage', 'affichage', '3', '3', 'suggestion', '', '', '', ''], ['test', 'T2', 'stocks', 'stocks', '3', '3', 'suggestion', '', '', '', ''], ['test', 'T3', 'documentation', 'documentation', '3', '3', 'suggestion', '', '', '', ''], ['evaluation', '', '', '', '', '', 'heldout_only', '3', '3', '3', '1']],'import re,unicodedata\nfrom collections import Counter,defaultdict\nfrom functools import cmp_to_key\n\nLABELS=(\'affichage\',\'documentation\',\'stocks\')\nCOLUMNS=(\'kind\',\'ticket_id\',\'expected\',\'suggested\',\'known_tokens\',\'total_tokens\',\'status\',\'test_count\',\'covered\',\'correct\',\'baseline_correct\')\n\ndef tokens(text):\n    if not isinstance(text,str) or not text or len(text)>200 or any(ord(c)<32 and c not in \'\\t\\n\\r\' for c in text):raise ValueError(\'invalid ticket text\')\n    text=unicodedata.normalize(\'NFKD\',text.casefold())\n    text=\'\'.join(c for c in text if not unicodedata.combining(c))\n    parts=re.findall(r\'[^\\W_]+\',text,re.UNICODE)\n    if not 1<=len(parts)<=64 or any(len(x)>64 for x in parts):raise ValueError(\'invalid token count or length\')\n    return parts\n\ndef classify(records):\n    if not records:return []\n    if len(records)>100000:raise ValueError(\'row limit\')\n    seen=set();train_keys=set();test_keys=set();train_docs=Counter();counts={c:Counter() for c in LABELS};queries=[]\n    for kind,key,category,text in records:\n        if not re.fullmatch(r\'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\',key) or key in seen:raise ValueError(\'invalid or duplicate ticket id\')\n        seen.add(key)\n        if kind not in (\'train\',\'test\',\'predict\') or (category not in LABELS if kind in (\'train\',\'test\') else category!=\'\'):raise ValueError(\'invalid split or category\')\n        words=tokens(text)\n        # Sort the bag to catch reordering as well as case/accent duplicates in the two labelled splits.\n        bag=tuple(sorted(Counter(words).items()))\n        if kind==\'train\':\n            if bag in train_keys:raise ValueError(\'duplicate training text\')\n            train_keys.add(bag);train_docs[category]+=1;counts[category].update(words)\n        else:\n            if kind==\'test\':\n                if bag in test_keys:raise ValueError(\'duplicate test text\')\n                test_keys.add(bag)\n            queries.append((kind,key,category,words))\n    if train_keys&test_keys:raise ValueError(\'training/test overlap\')\n    if not queries or any(train_docs[c]<2 for c in LABELS):raise ValueError(\'need two training texts per category and query rows\')\n    vocab=set().union(*(counts[c] for c in LABELS));size=len(vocab)\n    if not 1<=size<=40000:raise ValueError(\'vocabulary limit\')\n    totals={c:sum(counts[c].values())+size for c in LABELS}\n    # Compare exact unnormalised posterior scores; common total number of train docs cancels.\n    denominators={c:[totals[c]**n for n in range(65)] for c in LABELS}\n    majority=min(LABELS,key=lambda c:(-train_docs[c],c))\n    def cmp(a,b):\n        cross=a[1]*b[2]-b[1]*a[2]\n        if cross:return -1 if cross>0 else 1\n        return (a[0]>b[0])-(a[0]<b[0])\n    out=[];metrics=[0,0,0,0]\n    for kind,key,category,words in sorted(queries,key=lambda item:item[1]):\n        known=Counter(w for w in words if w in vocab);n=sum(known.values());m=len(words);suggest=\'\';status=\'insufficient_known_words\'\n        if n>=2 and 2*n>=m:\n            scores=[]\n            for c in LABELS:\n                numerator=train_docs[c]\n                for word,frequency in known.items():numerator*=(counts[c][word]+1)**frequency\n                scores.append((c,numerator,denominators[c][n]))\n            scores.sort(key=cmp_to_key(cmp));a,b=scores[:2]\n            # This is an odds-ratio rule, not a calibrated probability or accuracy claim.\n            if a[1]*b[2]>=2*b[1]*a[2]:suggest=a[0];status=\'suggestion\'\n            else:status=\'ambiguous_review\'\n        if kind==\'test\':\n            metrics[0]+=1;metrics[1]+=bool(suggest);metrics[2]+=suggest==category;metrics[3]+=majority==category\n        out.append((kind,key,category,suggest,n,m,status,\'\',\'\',\'\',\'\'))\n    out.append((\'evaluation\',\'\',\'\',\'\',\'\',\'\',\'heldout_only\' if metrics[0] else \'no_heldout_data\',*metrics))\n    return out\n\nout.extend(classify([(r["kind"],r["ticket_id"],r["category"],r["text"]) for r in rows]))\n'


PRICE_GRID_HEADER='side,version,line_id,currency,unit,condition,base_quantity,price_minor'
PRICE_GRID_COLUMNS='line_id,old_version,new_version,old_count,new_count,old_price_minor,new_price_minor,delta_minor,status,mismatch_fields'
PRICE_GRID_TITLE='Comparaison des versions de grilles tarifaires'
PRICE_GRID_DESCRIPTION='Compare deux grilles de prix déclarées à ligne identique. Signale les ajouts, retraits, doublons et différences de devise, unité, condition commerciale ou quantité tarifaire. Calcule l’écart exact seulement lorsque ces paramètres correspondent.'
PRICE_GRID_GUIDE=('Comparaison des versions de grilles tarifaires', 'Compare deux grilles de prix déclarées à ligne identique. Signale les ajouts, retraits, doublons et différences de devise, unité, condition commerciale ou quantité tarifaire. Calcule l’écart exact seulement lorsque ces paramètres correspondent. CSV : side old/new, deux identifiants de versions distincts, line_id identifiant de ligne stable, currency code de devise déclaré à trois lettres majuscules, unit et condition (identifiants opaques, une condition différente implique une nouvelle référence ou un écart à examiner), base_quantity quantité de tarification entière positive, price_minor prix déclaré entier en unité monétaire mineure pour cette quantité. Pas de conversion de devise, unité, taxes ou conditions, pas de calcul de remise ni de prix à appliquer. delta_minor est nouveau moins ancien dans la même devise pour la même quantité. Les doublons ne sont jamais appariés arbitrairement. Les deux grilles doivent être non vides et ne contenir qu’une seule version chacune. Maximum 100000 lignes, identifiants ASCII 1–64 caractères, quantités 1–10^9, prix 0–10^12. Aucun fichier source ni tarif réel modifié.')
def compile_price_grid(spec):
    if set(spec)-{"kind"} or spec.get("kind","price_grid")!="price_grid":raise ValueError("invalid price grid contract")
    return PRICE_GRID_HEADER,PRICE_GRID_COLUMNS,'old,V1,A,EUR,piece,STD,1,100\nnew,V2,A,EUR,piece,STD,1,125\nold,V1,B,EUR,lot,STD,10,1000\nnew,V2,B,USD,lot,STD,10,900\nold,V1,C,EUR,piece,STD,1,50\nnew,V2,D,EUR,piece,STD,1,80\n',[['A', 'V1', 'V2', '1', '1', '100', '125', '25', 'increased', ''], ['B', 'V1', 'V2', '1', '1', '1000', '900', '', 'not_comparable', 'currency'], ['C', 'V1', 'V2', '1', '0', '50', '', '', 'removed', ''], ['D', 'V1', 'V2', '0', '1', '', '80', '', 'added', '']],"import re\nfrom collections import defaultdict\nID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}')\nCURRENCY=re.compile(r'[A-Z]{3}')\nN=re.compile(r'[0-9]{1,13}')\ndef compare_tariffs(records):\n    if len(records)>100000: raise ValueError('input bound')\n    versions={}; entries=defaultdict(lambda:{'old':[],'new':[]})\n    for side,version,line,currency,unit,condition,base,amount in records:\n        if side not in ('old','new') or not all(ID.fullmatch(v) for v in (version,line,unit,condition)) or not CURRENCY.fullmatch(currency):\n            raise ValueError('invalid identifiers or currency')\n        if not N.fullmatch(base) or not N.fullmatch(amount) or not 1<=int(base)<=10**9 or int(amount)>10**12:\n            raise ValueError('invalid declared amount or base quantity')\n        if versions.setdefault(side,version)!=version: raise ValueError('mixed version on one side')\n        entries[line][side].append((currency,unit,condition,int(base),int(amount)))\n    if not records:return []\n    if set(versions)!= {'old','new'} or versions['old']==versions['new']:raise ValueError('two distinct nonempty grid versions required')\n    result=[]\n    for line,by_side in sorted(entries.items()):\n        old,new=by_side['old'],by_side['new']\n        a=old[0] if len(old)==1 else None\n        b=new[0] if len(new)==1 else None\n        delta='';reason=''\n        if len(old)>1 or len(new)>1: status='ambiguous_duplicate'\n        elif not old:status='added'\n        elif not new:status='removed'\n        else:\n            fields=('currency','unit','conditions','base_quantity')\n            reason='+'.join(f for f,x,y in zip(fields,a[:4],b[:4]) if x!=y)\n            if reason:status='not_comparable'\n            else:\n                delta=b[4]-a[4]\n                status='increased' if delta>0 else 'decreased' if delta<0 else 'unchanged'\n        result.append((line,versions['old'],versions['new'],len(old),len(new),a[4] if a else '',b[4] if b else '',delta,status,reason))\n    return result\nout.extend(compare_tariffs([tuple(row[k] for k in ('side','version','line_id','currency','unit','condition','base_quantity','price_minor')) for row in rows]))\n"


COMPLAINT_QUEUE_HEADER='kind,ticket_id,category,queue,opened_minute,minutes,status'
COMPLAINT_QUEUE_COLUMNS='kind,queue,ticket_id,category,age_minutes,due_minute,remaining_minutes,review_order,status,open_count,overdue_count'
COMPLAINT_QUEUE_TITLE='Suivi des réclamations ouvertes par file et échéance'
COMPLAINT_QUEUE_DESCRIPTION='Analyse les réclamations déjà catégorisées par l’opérateur selon les files et délais déclarés. Calcule l’âge, l’échéance et le reste de temps, classe chaque file par échéance et signale les catégories non configurées pour revue humaine.'
COMPLAINT_QUEUE_GUIDE=('Suivi des réclamations ouvertes par file et échéance', 'Analyse les réclamations déjà catégorisées par l’opérateur selon les files et délais déclarés. Calcule l’âge, l’échéance et le reste de temps, classe chaque file par échéance et signale les catégories non configurées pour revue humaine. Une ligne snapshot avec minutes = date d’observation sur un repère civil continu ; lignes policy category, queue, minutes = délai cible strictement positif ; lignes ticket ticket_id, category, opened_minute, status open/closed. Les autres champs restent vides. Aucun texte ni donnée personnelle, catégorie fournie par l’opérateur et jamais inférée. Identifiants opaques ASCII 1–64 caractères, minutes entières de 0 à 10^12, délai 1..10^9, 100000 lignes maximum. Le classement d’une file se fait par échéance, puis ouverture, puis identifiant. Les tickets fermés sont exclus du tableau, les catégories non configurées sont signalées sans file attribuée. Les doublons et dates futures bloquent le calcul. Un délai cible atteint n’est pas encore dépassé. Le logiciel ne définit pas de délai légal, n’arbitre pas de réclamation et ne réalise ni affectation, ni contact, ni action automatique.')
def compile_complaint_queue(spec):
    if set(spec)-{"kind"} or spec.get("kind","complaint_queue")!="complaint_queue":raise ValueError("invalid complaint contract")
    return COMPLAINT_QUEUE_HEADER,COMPLAINT_QUEUE_COLUMNS,'snapshot,,,,,100,\npolicy,,billing,finance,,20,\npolicy,,shipping,operations,,10,\npolicy,,returns,finance,,30,\nticket,A,billing,,75,,open\nticket,B,returns,,70,,open\nticket,C,shipping,,95,,open\nticket,D,unknown,,85,,open\nticket,E,billing,,50,,closed\n',[['ticket', 'finance', 'A', 'billing', '25', '95', '-5', '1', 'overdue', '', ''], ['ticket', 'finance', 'B', 'returns', '30', '100', '0', '2', 'at_limit', '', ''], ['summary', 'finance', '', '', '', '', '', '', 'open_queue', '2', '1'], ['ticket', 'operations', 'C', 'shipping', '5', '105', '5', '1', 'within_target', '', ''], ['summary', 'operations', '', '', '', '', '', '', 'open_queue', '1', '0'], ['ticket', '', 'D', 'unknown', '15', '', '', '', 'unknown_category_review', '', ''], ['summary', '', '', '', '', '', '', '', 'unmapped_open', '1', '']],"import re\nfrom collections import defaultdict\nID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}')\nN=re.compile(r'[0-9]{1,13}')\ndef number(s,maximum):\n    if not N.fullmatch(s) or int(s)>maximum:raise ValueError('invalid declared minute')\n    return int(s)\ndef review_complaints(records):\n    if len(records)>100000:raise ValueError('maximum 100000 rows')\n    if not records:return []\n    policies={};tickets={};asof=None\n    for kind,key,category,queue,opened,minutes,status in records:\n        if kind=='snapshot':\n            if asof is not None or any((key,category,queue,opened,status)):raise ValueError('invalid snapshot')\n            asof=number(minutes,10**12)\n        elif kind=='policy':\n            if key or opened or status or not ID.fullmatch(category) or not ID.fullmatch(queue) or category in policies:raise ValueError('invalid or duplicate policy')\n            duration=number(minutes,10**9)\n            if duration<1:raise ValueError('positive target required')\n            policies[category]=(queue,duration)\n        elif kind=='ticket':\n            if queue or minutes or not ID.fullmatch(key) or not ID.fullmatch(category) or key in tickets or status not in ('open','closed'):raise ValueError('invalid or duplicate ticket')\n            tickets[key]=(category,number(opened,10**12),status)\n        else:raise ValueError('invalid kind')\n    if asof is None:raise ValueError('missing snapshot')\n    if any(opened>asof for category,opened,status in tickets.values()):raise ValueError('future ticket')\n    groups=defaultdict(list);unknown=[]\n    for key,(category,opened,status) in tickets.items():\n        if status=='closed':continue\n        if category not in policies:\n            unknown.append((key,category,asof-opened));continue\n        queue,duration=policies[category];due=opened+duration\n        groups[queue].append((due,opened,key,category))\n    out=[]\n    for queue,items in sorted(groups.items()):\n        overdue=0\n        for rank,(due,opened,key,category) in enumerate(sorted(items),1):\n            remaining=due-asof;overdue+=remaining<0\n            status='overdue' if remaining<0 else 'at_limit' if remaining==0 else 'within_target'\n            out.append(('ticket',queue,key,category,asof-opened,due,remaining,rank,status,'',''))\n        out.append(('summary',queue,'','','','','','','open_queue',len(items),overdue))\n    for key,category,age in sorted(unknown):out.append(('ticket','',key,category,age,'','','','unknown_category_review','',''))\n    if unknown:out.append(('summary','','','','','','','','unmapped_open',len(unknown),''))\n    return out\nout.extend(review_complaints([tuple(row[k] for k in ('kind','ticket_id','category','queue','opened_minute','minutes','status')) for row in rows]))\n"

CHANNEL_CONTRIBUTION_HEADER='record_id,channel,currency,net_sales_minor,cost_minor,fee_minor'
CHANNEL_CONTRIBUTION_COLUMNS='channel,currency,records,net_sales_minor,known_cost_minor,known_fee_minor,missing_cost_records,missing_fee_records,contribution_minor,status'
CHANNEL_CONTRIBUTION_TITLE='Contribution commerciale par canal et devise'
CHANNEL_CONTRIBUTION_DESCRIPTION='Une ligne par événement unique du même périmètre et de la même période. Montants signés en unités monétaires mineures (centimes pour EUR), net de remises et remboursements déjà déclarés, hors taxes, coûts directs et frais explicitement fournis. Une cellule vide de coût ou frais signifie inconnu et empêche le calcul de contribution du groupe ; zéro doit être explicite. Pour une annulation, saisir les contre-écritures signées cohérentes. Sépare les devises et canaux sans conversion, ne constitue ni bénéfice comptable ni conseil fiscal, ne modifie aucun paiement.'
CHANNEL_CONTRIBUTION_GUIDE=('Contribution commerciale par canal et devise','Une ligne par événement unique du même périmètre et de la même période. Montants signés en unités monétaires mineures (centimes pour EUR), net de remises et remboursements déjà déclarés, hors taxes, coûts directs et frais explicitement fournis. Une cellule vide de coût ou frais signifie inconnu et empêche le calcul de contribution du groupe ; zéro doit être explicite. Pour une annulation, saisir les contre-écritures signées cohérentes. Sépare les devises et canaux sans conversion, ne constitue ni bénéfice comptable ni conseil fiscal, ne modifie aucun paiement.')
def compile_channel_contribution(spec):
    if set(spec)-{"kind"} or spec.get("kind","channel_contribution")!="channel_contribution":raise ValueError("invalid channel contribution contract")
    return CHANNEL_CONTRIBUTION_HEADER,CHANNEL_CONTRIBUTION_COLUMNS,'A,web,EUR,10000,6000,1000\nB,web,EUR,-1000,-500,-100\nC,web,USD,12000,5000,200\nD,retail,EUR,2000,,0\nE,retail,EUR,3000,500,100\n',[['retail', 'EUR', '2', '5000', '500', '100', '1', '0', '', 'incomplete_review'], ['web', 'EUR', '2', '9000', '5500', '900', '0', '0', '2600', 'complete'], ['web', 'USD', '1', '12000', '5000', '200', '0', '0', '6800', 'complete']],"import re\nID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')\nCUR=re.compile(r'[A-Z]{3}')\nINT=re.compile(r'-?[0-9]{1,13}')\ndef amount(value,optional=False):\n    if optional and value=='':return None\n    if not INT.fullmatch(value) or abs(int(value))>10**12:raise ValueError('invalid signed amount')\n    return int(value)\ndef channel_contribution(records):\n    if len(records)>100000:raise ValueError('maximum 100000 rows')\n    seen=set();groups={}\n    for key,channel,currency,net,cost,fee in records:\n        if not ID.fullmatch(key) or not ID.fullmatch(channel) or not CUR.fullmatch(currency) or key in seen:raise ValueError('invalid or duplicate record')\n        seen.add(key)\n        n,c,f=amount(net),amount(cost,True),amount(fee,True)\n        g=groups.setdefault((channel,currency),[0,0,0,0,0,0])\n        g[0]+=1;g[1]+=n\n        if c is None:g[4]+=1\n        else:g[2]+=c\n        if f is None:g[5]+=1\n        else:g[3]+=f\n    result=[]\n    for (channel,currency),(count,net,cost,fee,missing_cost,missing_fee) in sorted(groups.items()):\n        complete=not(missing_cost or missing_fee)\n        result.append((channel,currency,count,net,cost,fee,missing_cost,missing_fee,net-cost-fee if complete else '', 'complete' if complete else 'incomplete_review'))\n    return result\n\nout.extend(channel_contribution([tuple(row[k] for k in ('record_id','channel','currency','net_sales_minor','cost_minor','fee_minor')) for row in rows]))\n"

RENTAL_ROTATION_HEADER='record_id,rotation_id,currency,kind,amount_minor,minutes,hour_rate_minor'
RENTAL_ROTATION_COLUMNS='rotation_id,currency,cap_minor,transport_minor,refurbishment_minor,labor_minor_times_60,total_minor_times_60,total_minor_rounded,delta_minor_times_60,status,missing_categories'
RENTAL_ROTATION_TITLE='Coût exact de rotation des locations'
RENTAL_ROTATION_DESCRIPTION='Comparer les coûts de transport, remise en état et temps interne déclarés avec un plafond unique par rotation et devise. Entrées en unités monétaires mineures et minutes ; une ligne budget, et au moins une ligne de chaque catégorie, même à zéro. Temps interne = minutes × taux horaire déclaré / 60 ; coûts et écarts exacts en soixantièmes, arrondi demi supérieur à l’affichage seulement. Catégories manquantes : résultat incomplet, aucun coût supposé. Aucune conversion, décision de dépense ou action sur le stock.'
RENTAL_ROTATION_GUIDE=(RENTAL_ROTATION_TITLE,RENTAL_ROTATION_DESCRIPTION)
def compile_rental_rotation(spec):
    if set(spec)-{"kind"} or spec.get("kind","rental_rotation")!="rental_rotation":raise ValueError("invalid rental rotation contract")
    return RENTAL_ROTATION_HEADER,RENTAL_ROTATION_COLUMNS,'A,R1,EUR,budget,1200,,\nB,R1,EUR,transport,300,,\nC,R1,EUR,refurbishment,100,,\nD,R1,EUR,labor,,20,2400\nE,R2,USD,budget,100,,\nF,R2,USD,transport,0,,\nG,R2,USD,refurbishment,0,,\n',[['R1', 'EUR', '1200', '300', '100', '48000', '72000', '1200', '0', 'at_cap', ''], ['R2', 'USD', '100', '0', '0', '', '', '', '', 'incomplete_review', 'labor']],"import re\nID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')\nCUR=re.compile(r'[A-Z]{3}')\nN=re.compile(r'[0-9]{1,13}')\ndef num(v):\n    if not N.fullmatch(v) or int(v)>10**12: raise ValueError('invalid declared integer')\n    return int(v)\ndef rental_rotation(records):\n    if len(records)>100000: raise ValueError('maximum 100000 rows')\n    seen=set();groups={}\n    for rid,rotation,cur,kind,amount,minutes,rate in records:\n        if not ID.fullmatch(rid) or not ID.fullmatch(rotation) or not CUR.fullmatch(cur) or rid in seen: raise ValueError('invalid or duplicate record')\n        seen.add(rid)\n        g=groups.setdefault((rotation,cur),{})\n        if kind in ('budget','transport','refurbishment'):\n            if minutes or rate or (kind=='budget' and kind in g): raise ValueError('inconsistent amount or duplicate budget')\n            g[kind]=g.get(kind,0)+num(amount)\n        elif kind=='labor':\n            if amount: raise ValueError('literal amount on labor row')\n            g[kind]=g.get(kind,0)+num(minutes)*num(rate)\n        else: raise ValueError('invalid category')\n    result=[]\n    for (rotation,cur),g in sorted(groups.items()):\n        missing=[k for k in ('budget','transport','refurbishment','labor') if k not in g]\n        cap,transport,repair,labor=(g.get(k,'') for k in ('budget','transport','refurbishment','labor'))\n        prefix=[rotation,cur,cap,transport,repair,labor]\n        if missing: result.append(prefix+['','','','incomplete_review',','.join(missing)]);continue\n        total=(transport+repair)*60+labor;delta=total-cap*60\n        result.append(prefix+[total,(total+30)//60,delta,'over_cap' if delta>0 else 'at_cap' if delta==0 else 'within_cap',''])\n    return result\nout.extend(rental_rotation([tuple(row[k] for k in ('record_id','rotation_id','currency','kind','amount_minor','minutes','hour_rate_minor')) for row in rows]))\n"

RECIPE_COST_HEADER='record_id,recipe_id,currency,kind,ingredient,unit,net_qty,yield_bp,price_minor,price_qty,portions,target_minor_per_portion'
RECIPE_COST_COLUMNS='recipe_id,currency,ingredients,missing_prices,portions,target_minor_per_portion,cost_minor_num,cost_minor_den,cost_minor_rounded,delta_minor_num,delta_minor_den,status'
RECIPE_COST_TITLE='Coût matière exact par portion de recette'
RECIPE_COST_DESCRIPTION='Calculer le coût matière consommée par portion selon quantité nette, rendement de chaque ingrédient (points de base), prix déclaré en unités monétaires mineures pour une quantité de 1, 10, 100, 1000 ou 10000 de la même unité déclarée, nombre de portions et cible du coût par portion. Comparaison exacte par devise, arrondi demi supérieur à l’affichage uniquement. Prix absent, recette ou ingrédients manquants : revue nécessaire, aucun prix inventé. Au maximum 32 ingrédients par recette et devise. Aucun calcul de marge après autres charges, conseil nutritionnel, action sur stock ni commande.'
RECIPE_COST_GUIDE=(RECIPE_COST_TITLE,RECIPE_COST_DESCRIPTION)
def compile_recipe_cost(spec):
    if set(spec)-{"kind"} or spec.get("kind","recipe_cost")!="recipe_cost":raise ValueError("invalid recipe cost contract")
    return RECIPE_COST_HEADER,RECIPE_COST_COLUMNS,'A,R1,EUR,recipe,,,,,,,4,150\nB,R1,EUR,ingredient,I1,g,400,8000,1000,1000,,\nC,R1,EUR,ingredient,I2,g,100,10000,200,100,,\nD,R2,USD,recipe,,,,,,,1,100\nE,R2,USD,ingredient,I1,g,100,10000,,100,,\n',[['R1', 'EUR', '2', '0', '4', '150', '175', '1', '175', '25', '1', 'over_target'], ['R2', 'USD', '1', '1', '', '', '', '', '', '', '', 'incomplete_review']],"import re\nfrom fractions import Fraction\nID=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')\nCUR=re.compile(r'[A-Z]{3}')\nN=re.compile(r'[0-9]{1,13}')\ndef num(v,lo=0,hi=10**9):\n    if not N.fullmatch(v) or not lo<=int(v)<=hi:raise ValueError('invalid integer')\n    return int(v)\ndef recipe_cost(records):\n    if len(records)>100000:raise ValueError('maximum 100000 rows')\n    seen=set();groups={}\n    for rid,recipe,currency,kind,ingredient,unit,net,yield_bp,price,price_qty,portions,target in records:\n        if not ID.fullmatch(rid) or not ID.fullmatch(recipe) or not CUR.fullmatch(currency) or rid in seen:raise ValueError('invalid or duplicate row')\n        seen.add(rid)\n        g=groups.setdefault((recipe,currency),{'target':None,'items':{}})\n        if kind=='recipe':\n            if any((ingredient,unit,net,yield_bp,price,price_qty)) or g['target'] is not None:raise ValueError('invalid duplicate recipe')\n            g['target']=(num(portions,1,1000000),num(target))\n        elif kind=='ingredient':\n            if portions or target or not ID.fullmatch(ingredient) or not ID.fullmatch(unit) or ingredient in g['items'] or len(g['items'])>=32:raise ValueError('invalid or duplicate ingredient')\n            q=num(net,1);y=num(yield_bp,1,10000);base=num(price_qty,1)\n            if base not in (1,10,100,1000,10000):raise ValueError('supported pricing unit quantity required')\n            g['items'][ingredient]=None if price=='' else Fraction(q*10000*num(price),y*base)\n        else:raise ValueError('invalid kind')\n    out=[]\n    for (recipe,cur),g in sorted(groups.items()):\n        missing=sum(x is None for x in g['items'].values())\n        if g['target'] is None or not g['items'] or missing:\n            out.append([recipe,cur,len(g['items']),missing,'','','','','','','','incomplete_review']);continue\n        portions,target=g['target'];batch=sum(g['items'].values(),Fraction())\n        cost=batch/portions;delta=cost-target\n        out.append([recipe,cur,len(g['items']),0,portions,target,cost.numerator,cost.denominator,(2*cost.numerator+cost.denominator)//(2*cost.denominator),delta.numerator,delta.denominator,'over_target' if delta>0 else 'at_target' if delta==0 else 'within_target'])\n    return out\nout.extend(recipe_cost([tuple(row[k] for k in ('record_id','recipe_id','currency','kind','ingredient','unit','net_qty','yield_bp','price_minor','price_qty','portions','target_minor_per_portion')) for row in rows]))\n"
