import json
from pathlib import Path
root=Path(__file__).parent
q=json.loads((root/'production-queue.json').read_text())
jobs=[]
for lot in q['lots']:
    if lot['status']=='validated':continue
    for lane,meta in lot['lanes'].items():
        if meta.get('artifact'):continue
        script=meta.get('script')
        if script and (root/script).is_file():
            jobs.append({'lot':lot['id'],'lane':lane,'script':script})
print(json.dumps({'include':jobs[:24]},separators=(',',':')))
