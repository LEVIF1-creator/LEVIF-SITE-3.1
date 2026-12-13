"""Add selective indexes and use candidate-first FTS for occupation-filtered queries."""
import sqlite3
from server_v3 import search as legacy_search
def optimize(db):
    db.execute('CREATE INDEX IF NOT EXISTS occupation_cursor ON products(occupation,id)')
    db.execute('CREATE INDEX IF NOT EXISTS occupation_tech_cursor ON products(occupation,tech,id)')
    db.execute('ANALYZE')
def search(db,params):
    def val(k): return params.get(k,[''])[0][:256]
    if not val('occupation') or not val('q').strip(): return legacy_search(db,params)
    limit=min(100,max(1,int(val('limit') or 24)))
    clauses=['p.occupation=?','p.id>?','p.rowid IN (SELECT rowid FROM search WHERE rowid=p.rowid AND search MATCH ?)']
    args=[val('occupation'),val('after'),' AND '.join('"'+w.replace('"','""')+'"' for w in val('q').split())]
    for key in ('tech','tier','status'):
        if val(key): clauses.append('p.'+key+'=?'); args.append(val(key))
    db.row_factory=sqlite3.Row
    rows=[dict(r) for r in db.execute('SELECT p.* FROM products p WHERE '+' AND '.join(clauses)+' ORDER BY p.id LIMIT ?',args+[limit+1])]
    return dict(items=rows[:limit],next=rows[limit-1]['id'] if len(rows)>limit else None)
