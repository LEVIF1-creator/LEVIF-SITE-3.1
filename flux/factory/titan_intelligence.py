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
