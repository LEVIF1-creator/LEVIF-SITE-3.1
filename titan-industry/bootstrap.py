import argparse, json, sqlite3
from pathlib import Path
from engine import Engine, normalize

ROOT=Path(__file__).resolve().parent
SECTORS={'industrie':('industrie','usinage','fabrication','atelier','filtration','production'), 'numerique':('logiciel','informatique','cyber','donnees','numerique'), 'sante':('sante','medical','clinique','soins'), 'batiment':('batiment','construction','toiture','plomberie'), 'commerce':('vente','commerce','distribution','magasin'), 'agriculture':('agriculture','agricole','viticulture','elevage'), 'transport':('transport','logistique','livraison'), 'services':('conseil','formation','service','gestion')}
ALIASES={'developpeur logiciel':'programmeur logiciel','cyber securite':'cybersecurite','vente en ligne':'commerce electronique'}
def canonical(label):
    return ALIASES.get(normalize(label),normalize(label))
def classify(label):
    words=set(normalize(label).split())
    scores={k:len(words.intersection(v)) for k,v in SECTORS.items()}
    best=max(scores.values())
    return [k for k,v in scores.items() if v==best and v>0] or ['a_classifier']
def bootstrap(path,root=ROOT):
    e=Engine(path)
    e.db.executescript('CREATE TABLE IF NOT EXISTS reservations(kind TEXT,id TEXT,label TEXT,source TEXT,payload TEXT,PRIMARY KEY(kind,id)); CREATE INDEX IF NOT EXISTS reservation_kind ON reservations(kind);')
    b=json.loads((root/'baseline.json').read_text())
    p=json.loads((root/'parallel-reservations.json').read_text())['data']
    rows=[]
    for x in b['jobs']:rows.append(('job',x['code'],x['name'],'historical',x))
    for x in b['sites']:rows.append(('web',x['slug'],x['name'],'historical',x))
    for x in p['queues/occupation-review-001.json']['items']:rows.append(('job',x['id'],x['label'],'parallel',x))
    for key in ('registry/products-001.json','registry/products-002.json','registry/sites-001.json'):
        for x in p[key]:rows.append(('product',x['id'],x['title'],'parallel',x))
    with e.db:
        for kind,id,label,source,payload in rows:
            e.db.execute('INSERT INTO reservations VALUES(?,?,?,?,?) ON CONFLICT(kind,id) DO UPDATE SET label=excluded.label,source=excluded.source,payload=excluded.payload',(kind,id,label,source,json.dumps(payload,ensure_ascii=False)))
    return e
def review(e,kind,label,source=None):
    hits=[]
    for id,name,payload in e.db.execute('SELECT id,label,payload FROM reservations WHERE kind=?',(kind,)):
        aliases=[canonical(x) for x in name.split('/')]
        a=set(canonical(label).split())
        score=max((len(a&set(x.split()))/max(1,len(a|set(x.split()))) for x in aliases),default=0)
        if score>=.6 or (source and json.loads(payload).get('source')==source):hits.append({'id':id,'label':name,'score':score})
    return {'label':label,'sectors':classify(label),'status':'collision_review' if hits else 'source_review','matches':sorted(hits,key=lambda x:-x['score'])}
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--db',required=True)
    args=parser.parse_args()
    e=bootstrap(args.db)
    print(json.dumps(dict(e.db.execute('SELECT kind,count(*) FROM reservations GROUP BY kind')),ensure_ascii=False))
