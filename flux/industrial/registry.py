#!/usr/bin/env python3
"""Build a local indexed FLUX registry from existing catalogues; never modify sources."""
import argparse, json, sqlite3, pathlib, tempfile, os
def build(root, output):
    root=pathlib.Path(root)
    output=pathlib.Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=output.parent); os.close(fd)
    try:
        with sqlite3.connect(tmp) as db:
            db.executescript("""
            CREATE TABLE products(id TEXT PRIMARY KEY, family TEXT NOT NULL, occupation TEXT NOT NULL, title TEXT NOT NULL, benefit TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('described','validated','published')), source TEXT NOT NULL);
            CREATE INDEX occupation_idx ON products(occupation,family,id);
            CREATE INDEX status_idx ON products(status,id);
            CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED,title,benefit,occupation,tokenize='unicode61 remove_diacritics 2');
            """)
            def add(row):
                db.execute("INSERT INTO products VALUES(?,?,?,?,?,?,?)",row)
                db.execute("INSERT INTO search VALUES(?,?,?,?)",(row[0],row[3],row[4],row[2]))
            systems=json.loads((root/'metiers/systems.json').read_text(encoding='utf-8'))
            for occupation,items in sorted(systems.items()):
                for i,item in enumerate(items,1):
                    for family in ('python','make'):
                        add((f'legacy:{occupation}:{i:02}:{family}',family,occupation,item['title'],item['benefit'],'described','metiers/systems.json'))
            for item in json.loads((root/'sites/sites.json').read_text(encoding='utf-8')):
                add(('legacy:web:'+item['slug'],'web',item['slug'],item['nom'],item['accroche'],'described','sites/sites.json'))
            print(json.dumps(dict(db.execute("SELECT family,count(*) FROM products GROUP BY family"))))
        os.replace(tmp,output)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def query(dbpath, term, after='', limit=50):
    limit=max(1,min(100,int(limit)))
    with sqlite3.connect(dbpath) as db:
        db.row_factory=sqlite3.Row
        if term.strip():
            expression=' AND '.join('"'+x.replace('"','""')+'"' for x in term.split())
            rows=db.execute("SELECT p.* FROM search JOIN products p ON p.id=search.id WHERE search MATCH ? AND p.id>? ORDER BY p.id LIMIT ?",(expression,after,limit))
        else:
            rows=db.execute("SELECT * FROM products WHERE id>? ORDER BY id LIMIT ?",(after,limit))
        return [dict(r) for r in rows]
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='flux')
    p.add_argument('--db',required=True)
    p.add_argument('--query')
    p.add_argument('--after',default='')
    p.add_argument('--limit',type=int,default=50)
    a=p.parse_args()
    if a.query is None: build(a.root,a.db)
    else: print(json.dumps(query(a.db,a.query,a.after,a.limit),ensure_ascii=False))
