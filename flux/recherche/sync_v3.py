"""Rebuild V2-compatible public index without modifying source catalogues."""
import json, pathlib, hashlib, os, re
def sync(root):
    root=pathlib.Path(root)
    def read(p): return json.loads((root/p).read_text(encoding='utf-8'))
    out=root/'recherche/data'; out.mkdir(parents=True,exist_ok=True)
    names={x[0]:x[1] for lot in read('metiers/lots.json') for x in lot}
    groups={}
    for code,items in sorted(read('metiers/systems.json').items()):
        if not re.fullmatch(r'[A-Z][0-9]+',code): raise ValueError(code)
        for i,x in enumerate(items,1):
            groups.setdefault(code[0],[]).append(dict(code=code,name=names.get(code,code),title=x['title'],benefit=x['benefit'],n=i))
    segments=[]
    for key,rows in groups.items():
        for offset in range(0,len(rows),500):
            batch=rows[offset:offset+500]
            raw=json.dumps(batch,ensure_ascii=False,separators=(',',':')).encode()
            file=hashlib.sha256(raw).hexdigest()+'.json'
            (out/file).write_bytes(raw)
            segments.append(dict(key=key,file=file,codes=sorted({x['code'] for x in batch})))
    sites=[dict(name=s['nom'],title=s['nom'],benefit=s['accroche'],code=s['slug'],url='/flux/sites/'+s['dossier']+'/') for s in read('sites/sites.json')]
    demos=[]
    for version in ('v3.3','v3.4'):
        base=root/'web-library'/version
        if not (base/'audit.json').is_file(): continue
        for x in read('web-library/'+version+'/audit.json'):
            p=x['file']; parts=p.split('/')
            if len(parts)!=4 or parts[0]!='demos' or not parts[1].isdigit() or parts[2] not in ('essentiel','signature','prestige') or parts[3]!='index.html' or not (base/p).is_file(): continue
            label=version.upper()
            demos.append(dict(name='Métier '+label+' '+parts[1],title='Démonstration '+parts[2],code=label+'-'+parts[1],gamme=parts[2],url='/flux/web-library/'+version+'/'+p))
    manifest=dict(segments=segments,occupations=names,sites=sites,demos=demos)
    tmp=out/'public-index.tmp'; tmp.write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf-8'); os.replace(tmp,out/'public-index.json')
    return manifest
if __name__=='__main__': sync(pathlib.Path(__file__).resolve().parents[1])
