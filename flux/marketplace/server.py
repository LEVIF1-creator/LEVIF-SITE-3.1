from contextlib import closing
"""WSGI marketplace. Private persistent DB and files; checkout closed by default."""
import os,sqlite3,json,time,hmac,hashlib,secrets,pathlib,urllib.request,urllib.parse
def signature(raw,header,secret,now=None):
    parts=[x.split('=',1) for x in header.split(',') if '=' in x]
    ts=next((v for k,v in parts if k=='t'),'0')
    try:
        if abs((time.time() if now is None else now)-int(ts))>300:return False
    except ValueError:return False
    digest=hmac.new(secret.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(digest,v) for k,v in parts if k=='v1')
def stripe_session(sid):
    url='https://api.stripe.com/v1/checkout/sessions/'+urllib.parse.quote(sid,safe='')+'?expand[]=line_items'
    req=urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['STRIPE_SECRET_KEY']})
    with urllib.request.urlopen(req,timeout=15) as r:return json.load(r)
def fulfill(db,s):
    if s.get('payment_status')!='paid' or s.get('status')!='complete' or s.get('mode')!='payment':raise ValueError('unpaid')
    offer=db.execute('SELECT o.*,r.verified FROM offers o JOIN releases r USING(sku,version) WHERE link_id=?',(s.get('payment_link'),)).fetchone()
    items=s.get('line_items',{}).get('data',[])
    if not offer or not offer['verified'] or len(items)!=1 or s['line_items'].get('has_more') or items[0].get('quantity')!=1 or items[0].get('price',{}).get('id')!=offer['price_id'] or s.get('amount_total')!=offer['amount'] or s.get('currency')!=offer['currency']:raise ValueError('offer mismatch')
    email=(s.get('customer_details') or {}).get('email')
    if not email:raise ValueError('missing email')
    email=email.strip().lower()
    token=hmac.new(os.environ['FLUX_ORDER_SECRET'].encode(),s['id'].encode(),hashlib.sha256).hexdigest()
    with db:db.execute('INSERT OR IGNORE INTO orders(session_id,link_id,email,token_hash,created) VALUES(?,?,?,?,?)',(s['id'],offer['link_id'],email,hashlib.sha256(token.encode()).hexdigest(),int(time.time())))
    return token
LEGACY_PAYMENT_HTTP_PATHS=frozenset(('/unlock','/webhook','/download','/account/download'))

def application(env,start):
    def reply(status,data,extra=()):
        body=json.dumps(data,ensure_ascii=False).encode();start(status,[('Content-Type','application/json; charset=utf-8'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Content-Length',str(len(body)))]+list(extra));return [body]
    path=env.get('PATH_INFO','');method=env.get('REQUEST_METHOD');q=urllib.parse.parse_qs(env.get('QUERY_STRING',''))
    def val(k):return q.get(k,[''])[0][:256]
    # This legacy service does not revalidate refunds/disputes or deliver authenticated
    # encrypted archives. Keep its direct helpers for offline regression tests only.
    # Secure sandbox transport is the separate V17 loopback Node handler. No checkout
    # flag or inherited credential may reopen these old HTTP paths.
    if path in LEGACY_PAYMENT_HTTP_PATHS:
        return reply('503 Service Unavailable',{'checkout_open':False,'status':'secure_delivery_not_available'})
    try:
        with closing(sqlite3.connect(os.environ['FLUX_MARKET_DB'])) as db, db:
            db.row_factory=sqlite3.Row
            if path.startswith('/account/') and path!='/account/download':
                from customer_api import handle
                return handle(db,env,reply)
            if method=='GET' and path=='/catalogue':
                clauses=['p.published=1','p.sku>?'];args=[val('after')]
                for k in ('family','occupation','tier'):
                    if val(k):clauses.append('p.'+k+'=?');args.append(val(k))
                source='products p'
                if val('q').strip():
                    source+=' JOIN product_search f ON f.sku=p.sku';clauses.append('product_search MATCH ?');args.append(' AND '.join('"'+w.replace('"','""')+'"' for w in val('q').split()))
                rows=[dict(x) for x in db.execute('SELECT p.* FROM '+source+' WHERE '+' AND '.join(clauses)+' ORDER BY p.sku LIMIT 25',args)]
                return reply('200 OK',dict(items=rows[:24],next=rows[23]['sku'] if len(rows)>24 else None))
            if method=='GET' and path=='/product':
                p=db.execute('SELECT * FROM products WHERE sku=? AND published=1',(val('sku'),)).fetchone()
                if not p:return reply('404 Not Found',{})
                # Catalogue data stays available, but never expose an unusable legacy checkout.
                return reply('200 OK',dict(product=dict(p),checkout=None))
            if method=='POST' and path=='/unlock':
                if env.get('HTTP_ORIGIN')!='https://levif-art.fr':return reply('403 Forbidden',{})
                n=int(env.get('CONTENT_LENGTH') or 0)
                if not 0<n<=1024:return reply('400 Bad Request',{})
                sid=json.loads(env['wsgi.input'].read(n)).get('session_id','')
                import re
                if not isinstance(sid,str) or not re.fullmatch(r'cs_(?:live|test)_[A-Za-z0-9]{16,200}',sid):return reply('400 Bad Request',{})
                session=stripe_session(sid)
                if session.get('id')!=sid:return reply('400 Bad Request',{})
                if session.get('payment_status')!='paid':return reply('409 Conflict',{'unlocked':False})
                token=fulfill(db,session)
                row=db.execute('SELECT o.sku FROM orders a JOIN offers o USING(link_id) WHERE a.session_id=? AND a.revoked=0',(sid,)).fetchone()
                if not row:return reply('403 Forbidden',{})
                return reply('200 OK',{'unlocked':True,'sku':row['sku']},[('Set-Cookie','flux_purchase='+token+'; Path=/api/flux-market/; Secure; HttpOnly; SameSite=Strict; Max-Age=86400')])
            if method=='POST' and path=='/webhook':
                n=int(env.get('CONTENT_LENGTH') or 0)
                if not 0<n<=1048576:return reply('400 Bad Request',{})
                raw=env['wsgi.input'].read(n)
                if not signature(raw,env.get('HTTP_STRIPE_SIGNATURE',''),os.environ['STRIPE_WEBHOOK_SECRET']):return reply('400 Bad Request',{})
                event=json.loads(raw)
                if event['type'] in ('checkout.session.completed','checkout.session.async_payment_succeeded'):
                    s=stripe_session(event['data']['object']['id'])
                    if s.get('payment_status')=='paid':fulfill(db,s)
                return reply('200 OK',{'received':True})
            if method=='GET' and path in ('/download','/account/download'):
                if path=='/account/download':
                    import accounts
                    from http.cookies import SimpleCookie
                    cookie=SimpleCookie()
                    cookie.load(env.get('HTTP_COOKIE',''))
                    accounts.init(db)
                    uid=accounts.customer(db,cookie['flux_session'].value if 'flux_session' in cookie else '')
                    if not uid:return reply('401 Unauthorized',{})
                    row=db.execute('SELECT r.object_key,r.sha256 FROM customers c JOIN orders a ON a.email=c.email AND a.revoked=0 JOIN offers o ON o.link_id=a.link_id JOIN releases r ON r.sku=o.sku AND r.version=o.version WHERE c.id=? AND c.verified=1 AND r.sku=? AND r.version=? AND r.verified=1',(uid,val('sku'),val('version'))).fetchone()
                else:
                    auth=env.get('HTTP_AUTHORIZATION','')
                    if not auth:
                        from http.cookies import SimpleCookie
                        cookie=SimpleCookie();cookie.load(env.get('HTTP_COOKIE',''))
                        if 'flux_purchase' in cookie:auth='Bearer '+cookie['flux_purchase'].value
                    if not auth.startswith('Bearer ') or len(auth)!=71 or any(c not in '0123456789abcdef' for c in auth[7:]):return reply('401 Unauthorized',{})
                    row=db.execute('SELECT r.object_key,r.sha256 FROM orders a JOIN offers o USING(link_id) JOIN releases r USING(sku,version) WHERE a.token_hash=? AND a.revoked=0 AND r.verified=1',(hashlib.sha256(auth[7:].encode()).hexdigest(),)).fetchone()
                if not row:return reply('404 Not Found',{})
                root=pathlib.Path(os.environ['FLUX_PRIVATE_FILES']).resolve();p=(root/row['object_key']).resolve()
                if not p.is_relative_to(root) or not p.is_file():return reply('503 Service Unavailable',{})
                f=p.open('rb')
                try:
                    digest=hashlib.sha256()
                    for chunk in iter(lambda:f.read(65536),b''):digest.update(chunk)
                    if not hmac.compare_digest(digest.hexdigest(),row['sha256']):
                        f.close()
                        return reply('503 Service Unavailable',{})
                    length=f.tell();f.seek(0)
                    start('200 OK',[('Content-Type','application/octet-stream'),('Content-Disposition','attachment; filename="flux-product.zip"'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Content-Length',str(length))])
                    def stream():
                        try:
                            yield from iter(lambda:f.read(65536),b'')
                        finally:f.close()
                    return stream()
                except BaseException:
                    f.close()
                    raise
            return reply('404 Not Found',{})
    except (ValueError,KeyError):return reply('400 Bad Request',{})
    except (sqlite3.Error,OSError):return reply('503 Service Unavailable',{})
