import ast,json,hashlib
from pathlib import Path
ROOT=Path(__file__).parent
def plan():
    queue=json.loads((ROOT/'production-queue.json').read_text())
    registered={x['id'] for x in queue['lots']}
    result=[]
    for p in sorted(ROOT.glob('automations[0-9][0-9][0-9].py')):
        lot=p.stem[-3:]
        if lot in registered:continue
        files=[p,ROOT/f'package{lot}.py',ROOT/f'sites{lot}.py']
        if not all(f.is_file() for f in files):continue
        for f in files:ast.parse(f.read_text())
        result.append({'id':lot,'status':'queued','lanes':{'python':{'script':files[1].name,'count':48},'web':{'script':files[2].name,'count':48}},'source_hashes':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}})
    return result
if __name__=='__main__':
    print(json.dumps(plan(),indent=2))
