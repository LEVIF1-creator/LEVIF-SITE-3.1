import json,sys,hashlib,zipfile,ast
from pathlib import Path
ROOT=Path(__file__).parent
def specs(path):
    tree=ast.parse(path.read_text())
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('SPECS','SECTORS') for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(path)
def preflight(lane,lot):
    queue=json.loads((ROOT/'production-queue.json').read_text())
    assert len({x['id'] for x in queue['lots']})==len(queue['lots'])
    prefix='automations' if lane=='python' else 'sites'
    current=specs(ROOT/(prefix+lot+'.py'))
    ids=[x[0] for x in current]
    assert len(ids)==len(set(ids))
    for path in sorted(ROOT.glob(prefix+'[0-9][0-9][0-9].py')):
        if path.stem[-3:]>=lot:continue
        try:previous={x[0] for x in specs(path)}
        except (ValueError,TypeError):
            print('Legacy schema requires manual inventory:',path.name);continue
        assert not previous.intersection(ids),previous.intersection(ids)
    if lane=='python' and int(lot)>=56:
        from functional_audit import inventory
        collisions=inventory()['exact_body_collisions']
        flagged=[x for x in collisions if x['file']==prefix+lot+'.py']
        if flagged:
            raise ValueError('Functional collisions: '+json.dumps(flagged))
    print('Unique IDs against historical compatible manifests:',len(ids))
def verify(lane,out,lot):
    out=Path(out);rows=json.loads((out/'manifest.json').read_text())
    assert len(rows)==48 and len({r['file'] for r in rows})==48
    for r in rows:
        p=out/r['file'];assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256']
        with zipfile.ZipFile(p) as z:assert z.testzip() is None and 'README.md' in z.namelist()
    (out/'receipt.json').write_text(json.dumps({'lot':lot,'lane':lane,'status':'validated','count':len(rows)}))
    print('48 independent archive hashes verified')
if __name__=='__main__':
    if sys.argv[1]=='preflight':preflight(sys.argv[2],sys.argv[3])
    else:verify(sys.argv[2],sys.argv[3],sys.argv[4])
