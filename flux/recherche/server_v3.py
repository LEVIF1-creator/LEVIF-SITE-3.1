"""Read-only WSGI search API. Deploy behind a production WSGI server."""
import os, sqlite3, json
from urllib.parse import parse_qs
SCHEMA="""CREATE TABLE products(id TEXT PRIMARY KEY, occupation TEXT, tech TEXT, tier TEXT, status TEXT, title TEXT, benefit TEXT, url TEXT);
CREATE INDEX filters ON products(tech,occupation,tier,status,id);
CREATE VIRTUAL TABLE search USING fts5(title,benefit,occupation,content='products',content_rowid='rowid');"""
def search(db, params):
    def val(k): return params.get(k,[''])[0][:256]
    limit=min(100,max(1,int(val('limit') or 24)))
    clauses=['p.id > ?']; args=[val('after')]
    term=val('q').strip()
    source='products p'
    if term:
        source='search JOIN products p ON p.rowid=search.rowid'
        clauses.append('search MATCH ?'); args.append(' AND '.join('"'+w.replace('"','""')+'"' for w in term.split()))
    for key in ('occupation','tech','tier','status'):
        if val(key): clauses.append('p.'+key+' = ?'); args.append(val(key))
    db.row_factory=sqlite3.Row
    rows=[dict(r) for r in db.execute('SELECT p.* FROM '+source+' WHERE '+' AND '.join(clauses)+' ORDER BY p.id LIMIT ?',args+[limit+1])]
    return dict(items=rows[:limit],next=rows[limit-1]['id'] if len(rows)>limit else None)
def application(environ,start_response):
    status='200 OK'
    try:
        if environ.get('REQUEST_METHOD')!='GET' or environ.get('PATH_INFO')!='/search':
            status='404 Not Found'; result={'error':'not found'}
        else:
            from pathlib import Path
            uri=Path(os.environ['FLUX_SEARCH_DB']).resolve().as_uri()+'?mode=ro'
            with sqlite3.connect(uri,uri=True) as db: result=search(db,parse_qs(environ.get('QUERY_STRING','')))
    except ValueError: status='400 Bad Request'; result={'error':'invalid parameters'}
    except (sqlite3.Error,KeyError): status='503 Service Unavailable'; result={'error':'index unavailable'}
    body=json.dumps(result,ensure_ascii=False).encode()
    start_response(status,[('Content-Type','application/json; charset=utf-8'),('Content-Length',str(len(body))),('Cache-Control','no-store')])
    return [body]
