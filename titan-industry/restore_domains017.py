import json,sys
from pathlib import Path
from naf_arbitrate014 import run
from engine import normalize
ROOT=Path(__file__).resolve().parent
def build(out):
    out=Path(out);run(out)
    decisions=json.loads((ROOT/'naf-decisions-016.json').read_text())['decisions']
    excluded={r['code'] for r in decisions if r['decision']=='merge_existing'}
    rows=json.loads((out/'naf-all.json').read_text())
    selected=[r for r in rows[:500] if r['code'] not in excluded]
    baseline=json.loads((ROOT/'baseline.json').read_text())
    parallel=json.loads((ROOT/'parallel-reservations.json').read_text())['data']['registry/sites-001.json']
    labels=[x['name'] for x in baseline['sites']]+[x['title'] for x in parallel]+[x['label'] for x in selected]
    def tok(s):return set(normalize(s).split())-{'de','du','des','la','le','les','et','en','a'}
    added=[]
    for r in rows[500:]:
        a=tok(r['label'])
        if any(len(a&tok(s))/max(1,len(a|tok(s)))>=.5 for s in labels):continue
        selected.append(r);added.append(r);labels.append(r['label'])
        if len(selected)==500:break
    assert len(selected)==500 and len({r['code'] for r in selected})==500
    (out/'domains-restored-500.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2))
    print('Restored:',len(selected),'replacements:',json.dumps(added,ensure_ascii=False))
if __name__=='__main__':build(sys.argv[1])
