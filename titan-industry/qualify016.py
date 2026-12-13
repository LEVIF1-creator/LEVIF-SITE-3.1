import json,sys,re
from pathlib import Path
from engine import normalize
def run(src,out):
    src=Path(src);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=json.loads((src/'esco-review.json').read_text())
    report=[]
    for row in rows:
        a=set(normalize(row['label']).split())
        hits=[]
        for h in row.get('hits',[]):
            title=h.get('title','');uri=h.get('uri','')
            if not title or not uri:continue
            b=set(normalize(title).split())
            hits.append({'title':title,'uri':uri,'score':len(a&b)/max(1,len(a|b))})
        hits.sort(key=lambda h:-h['score'])
        report.append({'label':row['label'],'parents':hits,'status':'parent_review_required' if hits else 'no_parent_evidence'})
    (out/'qualification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Reviewed:',len(report),'with parent evidence:',sum(bool(r['parents']) for r in report))
    for r in report:print(r['label'],json.dumps(r['parents'][:2],ensure_ascii=False))
    print('ROME source files:',[p.name for p in src.glob('rome-*')])
if __name__=='__main__':run(*sys.argv[1:])
