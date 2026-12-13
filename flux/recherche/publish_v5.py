"""Generate public assets and measured inventory; no commercial status inference."""
import pathlib,json,hashlib
from sync_v3 import sync
from seo_v4 import build
def publish(root):
    root=pathlib.Path(root); m=sync(root); build(root)
    ids=set(); descriptions=0
    for s in m['segments']:
        raw=(root/'recherche/data'/s['file']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()+'.json'==s['file']
        for x in json.loads(raw):
            key=(x['code'],x['n'])
            if key in ids: raise ValueError('duplicate '+str(key))
            ids.add(key); descriptions+=1
    stats=dict(occupations=len(m['occupations']),descriptions=descriptions,variants=descriptions*2,sites=len(m['sites']),demos=len(m['demos']),segments=len(m['segments']),sellable=None,target=3500000)
    p=root/'recherche/inventory.json'; p.write_text(json.dumps(stats,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(stats))
if __name__=='__main__': publish(pathlib.Path(__file__).resolve().parents[1])
