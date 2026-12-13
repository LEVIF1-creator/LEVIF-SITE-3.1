"""Build server index from the public manifest, or an isolated synthetic benchmark."""
import argparse, json, sqlite3, pathlib, tempfile, os, time
from server_v3 import SCHEMA, search
def build(output, rows):
    output=pathlib.Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=output.parent); os.close(fd)
    try:
        with sqlite3.connect(tmp) as db:
            db.executescript(SCHEMA)
            db.executemany('INSERT INTO products VALUES(?,?,?,?,?,?,?,?)',rows)
            db.execute("INSERT INTO search(search) VALUES('rebuild')")
        os.replace(tmp,output)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def public_rows(root):
    root=pathlib.Path(root)
    manifest=json.loads((root/'public-index.json').read_text(encoding='utf-8'))
    for s in manifest['segments']:
        for x in json.loads((root/s['file']).read_text(encoding='utf-8')):
            for tech in ('Python','Make'):
                yield (f"legacy:{x['code']}:{x['n']:02}:{tech}",x['code'],tech,'','unknown',x['title'],x['benefit'],'/flux/metiers/fiches/'+x['code'].lower()+'/')
    for kind in ('sites','demos'):
        for x in manifest[kind]:
            yield (kind+':'+x['code']+':'+x.get('gamme',''),x['code'],'Web',x.get('gamme',''),'demo' if kind=='demos' else 'unknown',x['title'],x.get('benefit',''),x['url'])
def synthetic(n):
    for i in range(n):
        yield (f'test:{i:09}',f'M{i%10000:05}','Python' if i%2 else 'Make','', 'unknown',f'Stock planning {i}',f'Fixture {i%1000}','')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--db',required=True); p.add_argument('--data',default=str(pathlib.Path(__file__).parent/'data')); p.add_argument('--synthetic',type=int); a=p.parse_args()
    if a.synthetic is not None and pathlib.Path(a.db).exists(): p.error('Synthetic benchmark requires a new database path')
    t=time.perf_counter(); build(a.db,synthetic(a.synthetic) if a.synthetic is not None else public_rows(a.data)); elapsed=time.perf_counter()-t
    with sqlite3.connect(a.db) as db:
        count=db.execute('SELECT count(*) FROM products').fetchone()[0]; t=time.perf_counter(); result=search(db,{'q':['stock'],'limit':['24']}); latency=time.perf_counter()-t
    print(json.dumps(dict(rows=count,build_seconds=elapsed,query_seconds=latency,results=len(result['items']),synthetic=a.synthetic is not None)))
