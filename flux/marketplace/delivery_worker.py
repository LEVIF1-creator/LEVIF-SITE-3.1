"""Send private delivery codes to the verified Stripe customer email. Run as a single worker."""
import os,sqlite3,time,hmac,hashlib,smtplib,ssl
from email.message import EmailMessage
def deliver(db,send,secret):
    db.execute('CREATE TABLE IF NOT EXISTS delivery_log(session_id TEXT PRIMARY KEY, sent_at INTEGER NOT NULL)')
    db.commit()
    rows=db.execute('SELECT a.session_id,a.email,a.token_hash FROM orders a LEFT JOIN delivery_log d USING(session_id) WHERE d.session_id IS NULL AND a.revoked=0 ORDER BY a.created LIMIT 100').fetchall()
    for sid,email,expected in rows:
        token=hmac.new(secret.encode(),sid.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(),expected): raise ValueError('order secret mismatch')
        send(email,token)
        with db: db.execute('INSERT OR IGNORE INTO delivery_log VALUES(?,?)',(sid,int(time.time())))
    return len(rows)
def send_email(email,token):
    msg=EmailMessage();msg['From']=os.environ['FLUX_SMTP_FROM'];msg['To']=email;msg['Subject']='Votre livraison FLUX'
    msg.set_content('Votre commande est validée. Accédez à https://levif-art.fr/flux/marketplace/commande.html et saisissez votre code privé :\n\n'+token+'\n\nNe partagez pas ce code.')
    with smtplib.SMTP_SSL(os.environ['FLUX_SMTP_HOST'],int(os.getenv('FLUX_SMTP_PORT','465')),context=ssl.create_default_context(),timeout=20) as s:
        s.login(os.environ['FLUX_SMTP_USER'],os.environ['FLUX_SMTP_PASSWORD']);s.send_message(msg)
if __name__=='__main__':
    with sqlite3.connect(os.environ['FLUX_MARKET_DB']) as db: print(deliver(db,send_email,os.environ['FLUX_ORDER_SECRET']))
