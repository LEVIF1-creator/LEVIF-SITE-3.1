#!/usr/bin/env python3
"""Generate immutable segmented public catalogue from legacy sources."""
import json, pathlib, hashlib, collections
def build(root):
    root=pathlib.Path(root)
    out=root/'recherche'/'data'
    out.mkdir(parents=True,exist_ok=True)
    systems=json.loads((root/'metiers/systems.json').read_text(encoding='utf-8'))
    lots=json.loads((root/'metiers/lots.json').read_text(encoding='utf-8'))
    names={x[0]:x[1] for lot in lots for x in lot}
    sites=json.loads((root/'sites/sites.json').read_text(encoding='utf-8'))
    groups=collections.defaultdict(list)
    for code,items in sorted(systems.items()):
        for i,item in enumerate(items,1):
            for tech in ('python','make'):
                groups[code].append(dict(id=f'legacy:{code}:{i:02}:{tech}',metier=code,name=names.get(code,code),title=item['title'],benefit=item['benefit'],tech=tech,gamme='',status='non-verifie',url=f'/flux/metiers/fiches/{code.lower()}/'))
    for s in sites:
        groups['web'].append(dict(id='legacy:web:'+s['slug'],metier=s['slug'],name=s['nom'],title=s['nom'],benefit=s['accroche'],tech='web',gamme='',status='non-verifie',url='/flux/sites/'+s['dossier']+'/'))
    manifest=[]
    for group,rows in groups.items():
        for offset in range(0,len(rows),100):
            batch=rows[offset:offset+100]
            data=json.dumps(batch,ensure_ascii=False,separators=(',',':')).encode()
            filename=hashlib.sha256(data).hexdigest()+'.json'
            (out/filename).write_bytes(data)
            manifest.append(dict(file=filename,group=group,count=len(batch),name=batch[0]['name'],tech=sorted({x['tech'] for x in batch})))
    tmp=out/'manifest.tmp'
    tmp.write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf-8')
    tmp.replace(out/'manifest.json')
if __name__=='__main__': build(pathlib.Path(__file__).resolve().parents[1])
