"""Audit staging records without modifying the existing catalogue."""
import json,re,argparse
from pathlib import Path
from collections import Counter
def audit(root):
    seen={}; conflicts=[]; invalid=[]; counts={}
    for p in sorted(root.glob('python-*.json')):
        rows=json.loads(p.read_text(encoding='utf8'))
        counts[p.name]=len(rows)
        for r in rows:
            sku=r.get('sku','')
            if not isinstance(sku,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}',sku):
                invalid.append({'file':p.name,'sku':sku});continue
            if sku in seen:
                conflicts.append({'sku':sku,'file':p.name,'identical':seen[sku]==r});continue
            seen[sku]=r
    return {'files':counts,'rows':sum(counts.values()),'unique':len(seen),'duplicates':conflicts,'invalid':invalid},seen
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--staging',type=Path,default=Path(__file__).parent/'staging');p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    report,_=audit(a.staging)
    with a.report.open('x',encoding='utf8') as f: json.dump(report,f,ensure_ascii=False,indent=2)
    print({k:v for k,v in report.items() if k not in ('files','duplicates','invalid')})
    if report['duplicates'] or report['invalid']: raise SystemExit(1)
