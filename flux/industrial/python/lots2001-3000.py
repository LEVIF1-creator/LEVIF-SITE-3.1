import json,sys,math
from pathlib import Path
from collections import defaultdict
def run(rows, mode):
    if not isinstance(rows,list): raise ValueError('Liste requise')
    seen=set(); groups=defaultdict(list)
    for r in rows:
        if set(r)!= {'id','groupe','prevu','reel'} or not isinstance(r['id'],str) or not r['id'] or r['id'] in seen or not isinstance(r['groupe'],str): raise ValueError('Ligne invalide')
        seen.add(r['id'])
        if any(type(r[k]) not in (int,float) or not math.isfinite(r[k]) or r[k]<0 for k in ('prevu','reel')): raise ValueError('Valeur invalide')
        groups[r['groupe']].append(r)
    out=[]
    for g,rs in sorted(groups.items()):
        p=sum(r['prevu'] for r in rs); a=sum(r['reel'] for r in rs)
        v={'ecarts':lambda:a-p,'manquants':lambda:sum(max(0,r['prevu']-r['reel']) for r in rs),'excedents':lambda:sum(max(0,r['reel']-r['prevu']) for r in rs),'conformite':lambda:sum(r['prevu']==r['reel'] for r in rs),'taux':lambda:a/p if p else None,'priorites':lambda:[r['id'] for r in sorted(rs,key=lambda r:r['reel']-r['prevu']) if r['reel']<r['prevu']],'total':lambda:a,'moyenne':lambda:a/len(rs),'maximum':lambda:max(r['reel'] for r in rs),'dispersion':lambda:max(r['reel'] for r in rs)-min(r['reel'] for r in rs)}[mode]()
        out.append({'groupe':g,'resultat':v})
    return out
if __name__=='__main__':
    rows=json.loads(Path(sys.argv[2]).read_text(encoding='utf8'))
    with open(sys.argv[3],'x',encoding='utf8') as f: json.dump(run(rows,sys.argv[1]),f,ensure_ascii=False,indent=2)
