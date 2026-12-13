"""Register a verified private ZIP and optionally an existing Stripe offer. Never activates checkout."""
import argparse,hashlib,pathlib,sqlite3,zipfile,re,urllib.parse
def register(db,root,sku,version,key,expected):
    root=pathlib.Path(root).resolve(); p=(root/key).resolve()
    if not p.is_relative_to(root) or not p.is_file(): raise ValueError('invalid private file')
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',version): raise ValueError('invalid version')
    with p.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=expected: raise ValueError('hash mismatch')
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if not names or len(names)!=len(set(names)): raise ValueError('invalid ZIP entries')
        if any(n.startswith(('/','\\')) or '..' in pathlib.PurePosixPath(n.replace('\\','/')).parts or ':' in n for n in names): raise ValueError('unsafe ZIP path')
        if z.testzip(): raise ValueError('CRC failure')
    db.execute('PRAGMA foreign_keys=ON')
    with db:
        old=db.execute('SELECT object_key,sha256,verified FROM releases WHERE sku=? AND version=?',(sku,version)).fetchone()
        if old and tuple(old)!=(key,digest,1): raise ValueError('immutable release conflict')
        db.execute('INSERT OR IGNORE INTO releases(sku,version,object_key,sha256,verified) VALUES(?,?,?,?,1)',(sku,version,key,digest))
def bind_offer(db,sku,version,link_id,price_id,amount,currency,url):
    u=urllib.parse.urlsplit(url)
    if u.scheme!='https' or u.netloc!='buy.stripe.com' or not link_id.startswith('plink_') or not price_id.startswith('price_'): raise ValueError('invalid Stripe reference')
    db.execute('PRAGMA foreign_keys=ON')
    with db:
        p=db.execute('SELECT price_cents,currency FROM products WHERE sku=?',(sku,)).fetchone()
        if not p or tuple(p)!=(amount,currency): raise ValueError('price mismatch')
        values=(link_id,sku,version,price_id,amount,currency,url)
        old=db.execute('SELECT link_id,sku,version,price_id,amount,currency,url FROM offers WHERE link_id=?',(link_id,)).fetchone()
        if old and tuple(old)!=values: raise ValueError('existing link conflict')
        db.execute('INSERT OR IGNORE INTO offers(link_id,sku,version,price_id,amount,currency,url,enabled) VALUES(?,?,?,?,?,?,?,0)',values)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('database');p.add_argument('root');p.add_argument('sku');p.add_argument('version');p.add_argument('key');p.add_argument('sha256');a=p.parse_args()
    with sqlite3.connect(a.database) as db: register(db,a.root,a.sku,a.version,a.key,a.sha256)
