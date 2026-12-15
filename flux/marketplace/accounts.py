"""FLUX customer account primitives. Server-side only; no subscription activation."""
import hashlib,hmac,secrets,time,re
def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS customers(id TEXT PRIMARY KEY,email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,verified INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS customer_sessions(token_hash TEXT PRIMARY KEY,customer_id TEXT NOT NULL REFERENCES customers(id),expires INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS customer_entitlements(customer_id TEXT NOT NULL REFERENCES customers(id),sku TEXT NOT NULL,source TEXT NOT NULL,expires INTEGER,revoked INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(customer_id,sku,source));
    """)
def digest(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=1,maxmem=67108864).hex()
def register(db,email,password):
    email=email.strip().lower()
    if len(email)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email) or not 12<=len(password)<=128:
        raise ValueError("invalid credentials")
    salt=secrets.token_bytes(16)
    uid=secrets.token_hex(16)
    with db:
        db.execute("INSERT INTO customers(id,email,password_hash) VALUES(?,?,?)",(uid,email,salt.hex()+":"+digest(password,salt)))
    return uid
def login(db,email,password):
    if len(password)>128: return None
    row=db.execute("SELECT id,password_hash,verified FROM customers WHERE email=?",(email.strip().lower(),)).fetchone()
    salt,expected=row[1].split(":") if row else ("00"*16,"00"*64)
    valid=hmac.compare_digest(digest(password,bytes.fromhex(salt)),expected)
    if not row or not valid or not row[2]: return None
    token=secrets.token_urlsafe(32)
    with db:
        db.execute("DELETE FROM customer_sessions WHERE expires<=?",(int(time.time()),))
        db.execute("INSERT INTO customer_sessions VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),row[0],int(time.time())+86400))
    return token
def customer(db,token):
    if not token or len(token)>128:return None
    row=db.execute("SELECT s.customer_id FROM customer_sessions s JOIN customers c ON c.id=s.customer_id WHERE s.token_hash=? AND s.expires>? AND c.verified=1",(hashlib.sha256(token.encode()).hexdigest(),int(time.time()))).fetchone()
    return row[0] if row else None
def logout(db,token):
    with db:db.execute("DELETE FROM customer_sessions WHERE token_hash=?",(hashlib.sha256(token.encode()).hexdigest(),))
def entitlements(db,uid):
    return [r[0] for r in db.execute("SELECT DISTINCT sku FROM customer_entitlements WHERE customer_id=? AND revoked=0 AND (expires IS NULL OR expires>?)",(uid,int(time.time())))]

def init_verification(db):
    init(db)
    db.execute("CREATE TABLE IF NOT EXISTS customer_verifications(token_hash TEXT PRIMARY KEY,customer_id TEXT NOT NULL REFERENCES customers(id),expires INTEGER NOT NULL)")
    db.commit()

def issue_verification(db,uid):
    token=secrets.token_urlsafe(32)
    with db:
        db.execute("DELETE FROM customer_verifications WHERE customer_id=? OR expires<=?",(uid,int(time.time())))
        db.execute("INSERT INTO customer_verifications VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),uid,int(time.time())+1800))
    return token

def verify_email(db,token):
    if not token or len(token)>128:return False
    key=hashlib.sha256(token.encode()).hexdigest()
    with db:
        row=db.execute("DELETE FROM customer_verifications WHERE token_hash=? AND expires>? RETURNING customer_id",(key,int(time.time()))).fetchone()
        if not row:return False
        db.execute("UPDATE customers SET verified=1 WHERE id=?",(row[0],))
    return True
