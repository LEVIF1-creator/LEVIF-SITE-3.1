"""FLUX TITAN: additive read-only catalog API, standard library only.
Run: python catalog_api_v1.py --build then python catalog_api_v1.py
Deploy behind HTTPS reverse proxy; bind loopback by default.
"""
import argparse, json, sqlite3, pathlib, os, re, unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
ROOT=pathlib.Path(__file__).resolve().parent
DB=ROOT/'catalog-api-v1.sqlite'
GRADES=('Essentiel','Signature','Prestige')
def normalize(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
def build(root=ROOT, db=DB):
    manifest=json.loads((root/'partition-manifest.json').read_text(encoding='utf8'))
    tmp=db.with_suffix('.tmp')
    if tmp.exists(): tmp.unlink()
    with sqlite3.connect(tmp) as c:
        c.executescript('CREATE TABLE domains(id TEXT PRIMARY KEY, name TEXT, payload TEXT); CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED, name, tokenize="unicode61 remove_diacritics 2");')
        count=0
        for p in manifest['partitions']:
            path=(root/p['file']).resolve()
            if not path.is_relative_to(root.resolve()): raise ValueError('invalid path')
            rows=json.loads(path.read_text(encoding='utf8'))
            if len(rows)!=p['domains']: raise ValueError('partition count mismatch')
            for d in rows:
                c.execute('INSERT INTO domains VALUES(?,?,?)',(d['id'],d['name'],json.dumps(d,ensure_ascii=False)))
                c.execute('INSERT INTO search VALUES(?,?)',(d['id'],normalize(d['name'])))
                count+=1
    os.replace(tmp,db)
    return count
def query(c,q='',after='',limit=30):
    if not 1<=limit<=100 or len(q)>160 or len(after)>256: raise ValueError('invalid query')
    tokens=re.findall(r'\w+',normalize(q))
    if tokens:
        match=' AND '.join('"'+t+'"' for t in tokens)
        rows=c.execute('SELECT d.payload FROM search s JOIN domains d ON d.id=s.id WHERE search MATCH ? AND d.id>? ORDER BY d.id LIMIT ?',(match,after,limit+1)).fetchall()
    else:
        rows=c.execute('SELECT payload FROM domains WHERE id>? ORDER BY id LIMIT ?',(after,limit+1)).fetchall()
    items=[json.loads(r[0]) for r in rows[:limit]]
    return {'items':[dict(d,status='Bientôt disponible',gammes=GRADES) for d in items],'next':items[-1]['id'] if len(rows)>limit else None}
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if len(self.path)>2048: raise ValueError('URL too long')
            u=urlsplit(self.path); p=parse_qs(u.query,max_num_fields=8)
            with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c:
                if u.path=='/catalog':
                    data=query(c,p.get('q',[''])[0],p.get('after',[''])[0],int(p.get('limit',['30'])[0])); status=200
                elif u.path=='/domain':
                    row=c.execute('SELECT payload FROM domains WHERE id=?',(p.get('id',[''])[0],)).fetchone()
                    data=dict(json.loads(row[0]),status='Bientôt disponible',gammes=GRADES) if row else {'error':'not found'}
                    status=200 if row else 404
                else: status,data=404,{'error':'not found'}
        except ValueError: status,data=400,{'error':'invalid request'}
        except sqlite3.Error: status,data=503,{'error':'catalog unavailable'}
        body=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--build',action='store_true'); p.add_argument('--port',type=int,default=8080); a=p.parse_args()
    if a.build: print(build())
    else: ThreadingHTTPServer(('127.0.0.1',a.port),Handler).serve_forever()
