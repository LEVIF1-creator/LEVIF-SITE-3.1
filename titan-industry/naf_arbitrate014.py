import json,sys
from pathlib import Path
from audit013 import audit
def run(root):
    root=Path(root);audit(root)
    rows=json.loads((root/'naf-audit.json').read_text())
    for r in rows:
        r['decision']='hold_overlap_review' if r['matches'] else 'candidate_only'
        r['reason']='Existing catalogue overlap; no new domain ID allocated' if r['matches'] else 'No lexical overlap in snapshot; semantic review required'
    (root/'naf-decisions.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print('Held overlaps:',sum(r['decision']=='hold_overlap_review' for r in rows))
    for r in rows:
        if r['matches']:print(r['code'],r['label'],json.dumps(r['matches'],ensure_ascii=False))
if __name__=='__main__':run(sys.argv[1])
