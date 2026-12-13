import json,sys,hashlib,zipfile,ast
from pathlib import Path
ROOT=Path(__file__).parent
def specs(path):
    tree=ast.parse(path.read_text())
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('SPECS','SECTORS') for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(path)
def preflight(lane):
    queue=json.loads((ROOT/'production-queue.json').read_text())
    assert len({x['id'] for x in queue['lots']})==len(queue['lots'])
    prefix='automations' if lane=='python' else 'sites'
    current=specs(ROOT/(prefix+'021.py'))
    ids=[x[0] for x in current]
    assert len(ids)==len(set(ids))
    for old in ('019','020'):
        previous={x[0] for x in specs(ROOT/(prefix+old+'.py'))}
        assert not previous.intersection(ids),previous.intersection(ids)
    print('Unique IDs against lots 019 and 020:',len(ids))
def verify(lane,out):
    out=Path(out);rows=json.loads((out/'manifest.json').read_text())
    assert len(rows)==48 and len({r['file'] for r in rows})==48
    for r in rows:
        p=out/r['file'];assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256']
        with zipfile.ZipFile(p) as z:assert z.testzip() is None and 'README.md' in z.namelist()
    (out/'receipt.json').write_text(json.dumps({'lot':'021','lane':lane,'status':'validated','count':len(rows)}))
    print('48 independent archive hashes verified')
if __name__=='__main__':
    if sys.argv[1]=='preflight':preflight(sys.argv[2])
    else:verify(sys.argv[2],sys.argv[3])
