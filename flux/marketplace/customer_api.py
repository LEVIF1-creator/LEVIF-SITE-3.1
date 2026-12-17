"""Customer API. No payment or subscription activation."""
import hashlib,json,os,time
from http.cookies import SimpleCookie
import accounts

def handle(db,env,reply):
    path=env.get("PATH_INFO","")
    method=env.get("REQUEST_METHOD","")
    accounts.init_verification(db)
    cookie=SimpleCookie()
    try:cookie.load(env.get("HTTP_COOKIE",""))
    except Exception:pass
    token=cookie["flux_session"].value if "flux_session" in cookie else ""
    uid=accounts.customer(db,token)
    if method=="GET" and path=="/account/library":
        if not uid:return reply("401 Unauthorized",{})
        rows=db.execute("""SELECT DISTINCT p.sku,p.title,p.family,r.version
          FROM customers c JOIN orders a ON a.email=c.email AND a.revoked=0
          JOIN offers o ON o.link_id=a.link_id JOIN products p ON p.sku=o.sku
          JOIN releases r ON r.sku=o.sku AND r.version=o.version AND r.verified=1
          WHERE c.id=? AND c.verified=1
          ORDER BY p.sku,r.version LIMIT 200""",(uid,))
        return reply("200 OK",{"items":[dict(r) for r in rows],"pass_active":False})
    if method!="POST" or path not in ("/account/login","/account/logout","/account/verify"):
        return reply("404 Not Found",{})
    if env.get("HTTP_ORIGIN")!=os.getenv("FLUX_PUBLIC_ORIGIN","https://levif-art.fr"):
        return reply("403 Forbidden",{})
    if path=="/account/logout":
        if token:accounts.logout(db,token)
        return reply("200 OK",{},[("Set-Cookie","flux_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict")])
    n=int(env.get("CONTENT_LENGTH") or 0)
    if not 0<n<=4096:return reply("400 Bad Request",{})
    data=json.loads(env["wsgi.input"].read(n))
    if not isinstance(data,dict):return reply("400 Bad Request",{})
    now=int(time.time())
    key=hashlib.sha256((env.get("REMOTE_ADDR","unknown")+"|"+path).encode()).hexdigest()
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS account_rate(k TEXT PRIMARY KEY,window INTEGER NOT NULL,n INTEGER NOT NULL)")
        db.execute("DELETE FROM account_rate WHERE window<?",(now//900-1,))
        db.execute("INSERT INTO account_rate VALUES(?,?,1) ON CONFLICT(k) DO UPDATE SET n=CASE WHEN window=excluded.window THEN n+1 ELSE 1 END,window=excluded.window",(key,now//900))
        count=db.execute("SELECT n FROM account_rate WHERE k=?",(key,)).fetchone()[0]
    if count>10:return reply("429 Too Many Requests",{})
    if path=="/account/verify":
        value=data.get("token")
        return reply("200 OK" if isinstance(value,str) and accounts.verify_email(db,value) else "400 Bad Request",{})
    email,password=data.get("email"),data.get("password")
    if not isinstance(email,str) or not isinstance(password,str) or len(email)>254:return reply("400 Bad Request",{})
    session=accounts.login(db,email,password)
    if not session:return reply("401 Unauthorized",{})
    return reply("200 OK",{},[("Set-Cookie","flux_session="+session+"; Path=/; Max-Age=86400; Secure; HttpOnly; SameSite=Strict")])
