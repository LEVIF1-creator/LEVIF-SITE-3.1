"""Transactional import of producer JSONL; no payment activation."""
import sqlite3,json,re,argparse,pathlib
def ingest(db,rows):
    seen=set()
    with db:
        for x in rows:
            sku=x['sku']
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}',sku) or sku in seen: raise ValueError('invalid or duplicate SKU')
            seen.add(sku)
            values=(sku,x['title'],x['description'],x['family'],x['occupation'],x['tier'],x['price_cents'],x.get('currency','eur'))
            old=db.execute('SELECT sku,title,description,family,occupation,tier,price_cents,currency FROM products WHERE sku=?',(sku,)).fetchone()
            if old:
                if tuple(old)!=values: raise ValueError('existing SKU conflict: '+sku)
                continue
            db.execute('INSERT INTO products(sku,title,description,family,occupation,tier,price_cents,currency,published) VALUES(?,?,?,?,?,?,?,?,1)',values)
            db.execute('INSERT INTO product_search VALUES(?,?,?,?)',(sku,x['title'],x['description'],x['occupation']))
    return len(seen)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('database');p.add_argument('jsonl');a=p.parse_args()
    with sqlite3.connect(a.database) as db:
        db.executescript(pathlib.Path(__file__).with_name('schema.sql').read_text())
        with open(a.jsonl,encoding='utf-8') as f: print(ingest(db,(json.loads(line) for line in f if line.strip())))
