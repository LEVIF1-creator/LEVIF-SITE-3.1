import json
from pathlib import Path
from engine import normalize
from naf_import import build
ROOT=Path(__file__).resolve().parent
def audit(out):
    out=Path(out);build(out)
    b=json.loads((ROOT/'baseline.json').read_text())
    p=json.loads((ROOT/'parallel-reservations.json').read_text())['data']
    labels=[(x['slug'],x['name']) for x in b['sites']]+[(x['id'],x['title']) for x in p['registry/sites-001.json']]
    stop={'de','du','des','la','le','les','d','et','en','a'}
    def tokens(s):return set(normalize(s).split())-stop
    report=[]
    for x in json.loads((out/'domains-500.json').read_text()):
        a=tokens(x['label']);hits=[]
        for id,label in labels:
            z=tokens(label);score=len(a&z)/max(1,len(a|z))
            if score>=.5 or normalize(label)==normalize(x['label']):hits.append({'id':id,'label':label,'score':score})
        report.append({**x,'matches':hits,'status':'collision_review' if hits else 'no_lexical_collision'})
    (out/'naf-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('NAF audited:',len(report),'flagged:',sum(bool(x['matches']) for x in report))
if __name__=='__main__':
    import sys
    audit(sys.argv[1])
