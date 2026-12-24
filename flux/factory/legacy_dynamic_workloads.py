"""Independent, bounded exact-contract regression workload for older declarative products."""
from collections import defaultdict, Counter
from datetime import date
import hashlib,json,sqlite3
from contextlib import closing

def canonical_id(spec):
    return hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(',',':')).encode()).hexdigest().upper()

def approved_spec(state,profile):
    """Read only the exact admitted contract. Never infer schema from marketing title."""
    key=profile['sku'].removeprefix('FLUX-PY-INNOV-')
    path=state/'titan-queue.db'
    if path.resolve()!=path or not path.is_file():raise ValueError('admitted database missing')
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
            row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(key.lower(),)).fetchone()
    except sqlite3.Error as exc:
        raise ValueError('admitted database unavailable') from exc
    if not row or not isinstance(row[0],str) or len(row[0])>32768:raise ValueError('admitted contract missing')
    spec=json.loads(row[0])
    if not isinstance(spec,dict) or spec.get('kind')!=profile['kind'] or canonical_id(spec)!=key:raise ValueError('admitted contract mismatch')
    if 'contract' in profile and spec!=profile['contract']:raise ValueError('admitted contract changed')
    return spec

def cases(spec):
    kind=spec['kind'];rows=[];expected=[]
    if kind=='audit':
        checks=spec['checks'];seen=Counter()
        fields={'required':['required_value'],'date_order':['start_date','end_date'],'reference_match':['source_reference','target_reference'],'unique':[]}
        if not checks or any(c not in fields for c in checks):raise ValueError('unsupported historical check')
        cols=['record_id']+[f for c in checks for f in fields[c]]
        for i in range(5000):
            k=f'R{i//2:04}';p={'record_id':k,'required_value':'' if i%5==0 else 'complete','start_date':'2026-01-03' if i%7==0 else '2026-01-01','end_date':'2026-01-02','source_reference':'' if i%11==0 else 'ref-A','target_reference':'ref-B' if i%3==0 else 'ref-A'}
            rows.append([p[k] for k in cols])
            bad=set()
            if p['required_value']=='':bad.add('required')
            if date.fromisoformat(p['start_date'])>date.fromisoformat(p['end_date']):bad.add('date_order')
            if not (p['source_reference'] and p['target_reference']) or p['source_reference']!=p['target_reference']:bad.add('reference_match')
            if seen[k]:bad.add('unique')
            seen[k]+=1
            expected.extend([[k,c] for c in checks if c in bad])
    elif kind=='pipeline':
        stages=spec['stages']
        if stages not in (['unique','aggregate','alert'],['unique','aggregate','alert','rank']):raise ValueError('unsupported historical pipeline')
        data=[]
        for i in range(1000):
            g=f'G{i:04}';a=1+i%19;b=2+i%13;c=3+i%7;limit=a+b+c+(i%3-1)
            entries=[(f'{g}A',g,a,limit),(f'{g}B',g,b,limit),(f'{g}C',g,c,limit)]
            rows.extend([list(entries[x]) for x in (2,1,0,2,0)])
            data.extend(entries)
        groups=defaultdict(list)
        for _,g,v,lim in set(data):groups[g].append((v,lim))
        for g,items in groups.items():
            total=sum(x[0] for x in items);limit=items[0][1]
            if total>limit:expected.append([g,total,len(items),min(x[0] for x in items),max(x[0] for x in items),limit,total-limit])
        expected.sort(key=(lambda x:(-x[1],x[0])) if 'rank' in stages else lambda x:x[0])
        if 'rank' in stages:expected=[v+[n] for n,v in enumerate(expected,1)]
    elif kind=='allocation':
        # The admitted field order is compiler-defined: id, resource, available, requested, priority.
        requests=[];stocks={}
        for i in range(1000):
            g=f'G{i:04}';n=i%17
            stocks[g]=list(range(n))
            for j,(count,priority) in enumerate(((3,4),(9,2),(4,2),(0,1),(2,3))):
                row=[g+chr(65+j),g,n,count,priority];rows.append(row);requests.append(row)
        for key,group,available,count,priority in sorted(requests,key=lambda x:x[4]):
            units=stocks[group];given=units[:count];del units[:count]
            expected.append([key,len(given),count-len(given),len(units)])
    else:raise ValueError('unsupported historical contract')
    return rows,[[str(v) for v in x] for x in expected]
