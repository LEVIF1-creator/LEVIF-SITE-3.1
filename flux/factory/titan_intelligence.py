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
