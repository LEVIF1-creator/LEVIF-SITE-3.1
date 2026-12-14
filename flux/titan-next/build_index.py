"""Build a local indexed catalogue from curated taxonomy. No external dependencies."""
import json, sqlite3, pathlib, sys
root=pathlib.Path(__file__).resolve().parent
def build(target):
    cfg=json.loads((root/'taxonomy.json').read_text())
    db=sqlite3.connect(target)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,title TEXT NOT NULL,lane TEXT NOT NULL,status TEXT NOT NULL,description TEXT NOT NULL)")
        db.execute("CREATE INDEX IF NOT EXISTS filters ON products(lane,status,id)")
        db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id UNINDEXED,title,description,tokenize='unicode61 remove_diacritics 2')")
        families={f['id']:f for f in cfg['families']}
        def rows():
            for d in cfg['domains']:
                if d.get('web'):
                    for tier in ('Essentiel','Signature','Prestige'):
                        yield ('plan-web-'+d['id']+'-'+tier.lower(),'Site '+tier+' — '+d['name'],'web','planned',d['web'])
                if d.get('automation'):
                    for fid in d['families']:
                        f=families[fid]
                        for lane in ('python','make'):
                            yield ('plan-'+lane+'-'+d['id']+'-'+fid,f['title']+' — '+d['name'],lane,'planned',f['description'])
        for row in rows():
            cur=db.execute("INSERT OR IGNORE INTO products VALUES(?,?,?,?,?)",row)
            if cur.rowcount: db.execute("INSERT INTO search VALUES(?,?,?)",(row[0],row[1],row[4]))
        assert db.execute("SELECT count(*) FROM products").fetchone()==db.execute("SELECT count(*) FROM search").fetchone()
        print(db.execute("SELECT lane,count(*) FROM products GROUP BY lane").fetchall())
    db.close()
if __name__=='__main__':build(sys.argv[1] if len(sys.argv)>1 else 'titan.sqlite')
