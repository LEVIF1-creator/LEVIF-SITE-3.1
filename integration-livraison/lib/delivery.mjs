import {createHmac,randomBytes,timingSafeEqual} from 'node:crypto';
export const FROM = 'Ateliers LEVIF <ateliers@levif-art.fr>';
const GOOD = new Set(['checkout.session.completed','checkout.session.async_payment_succeeded']);
const id = (v, p) => typeof v === 'string' && v.startsWith(p) && /^[a-zA-Z0-9_]{5,128}$/.test(v);
const email = v => typeof v === 'string' && v.length <= 254 && /^[^\s<>,;@]+@[^\s<>,;@]+\.[^\s<>,;@]+$/.test(v);
const days = 7 * 86400;
const out = (status, body) => new Response(body, {status, headers:{'cache-control':'private, no-store','referrer-policy':'no-referrer','x-content-type-options':'nosniff'}});
export function sign(raw, secret, t) {
  return createHmac('sha256', secret).update(String(t)).update('.').update(raw).digest('hex');
}
function verified(raw, header, secret, now) {
  if (!header || header.length > 2048) return false;
  const times = header.split(',').filter(v=>v.startsWith('t=')).map(v=>v.slice(2));
  if(times.length!==1 || !/^\d{1,12}$/.test(times[0]) || Math.abs(now-Number(times[0]))>300) return false;
  const mac = Buffer.from(sign(raw,secret,times[0]),'hex');
  return header.split(',').filter(v=>/^v1=[a-f0-9]{64}$/.test(v)).some(v=>timingSafeEqual(mac,Buffer.from(v.slice(3),'hex')));
}
async function rawBody(req) {
  const reader=req.body?.getReader();
  if(!reader) throw Error('body');
  const chunks=[]; let bytes=0;
  while(true){const {done,value}=await reader.read();if(done)break; bytes+=value.length;
    if(bytes>262144){await reader.cancel();throw Error('body');} chunks.push(Buffer.from(value));}
  return Buffer.concat(chunks);
}
export function application({config,state,stripe,storage,mailer,clock=()=>Math.floor(Date.now()/1000),log=()=>{}}) {
  // A test checkout may send only to the owner's approved test mailbox.
  const entry=config.entry;
  const ready=config.enabled===true && config.account && /^[a-f0-9]{64}$/.test(entry?.sha256||'') &&
    id(entry.price,'price_') && id(entry.link,'plink_') && /^pilot\/[a-z0-9-]+\.zip$/.test(entry.path) &&
    Number.isSafeInteger(entry.amount) && entry.amount>0 && email(config.testTo);
  const scope='levif:delivery:test:'+config.account+':';
  function validSession(s,sid) {
    const line=s?.line_items?.data?.[0];
    return s?.id===sid && s.object==='checkout.session' && s.livemode===false && s.mode==='payment' &&
      s.status==='complete' && s.payment_status==='paid' && s.payment_link===entry.link &&
      s.currency==='eur' && s.amount_total===entry.amount && s.amount_subtotal===entry.amount &&
      s.line_items?.has_more===false && s.line_items.data.length===1 && line?.quantity===1 &&
      line?.amount_total===entry.amount && line?.amount_subtotal===entry.amount &&
      line?.price?.id===entry.price && line?.price?.unit_amount===entry.amount && line?.price?.currency==='eur';
  }
  function validPayment(p) {
    const c=p?.latest_charge;
    return p?.status==='succeeded' && p.livemode===false && p.amount_received===entry.amount && p.currency==='eur' &&
      c?.paid===true && c?.captured===true && c?.refunded===false && c?.amount_refunded===0 && c?.disputed===false &&
      c.payment_intent===p.id;
  }
  async function webhook(req) {
    if(!ready) return out(503,'Recette désactivée');
    if(req.method!=='POST') return out(405,'POST requis');
    let event;
    try{
      const raw=await rawBody(req);
      if(!verified(raw,req.headers.get('stripe-signature'),config.secret,clock())) return out(400,'Signature invalide');
      event=JSON.parse(raw.toString('utf8'));
    }catch{return out(400,'Requête invalide');}
    if(event?.object!=='event' || event.livemode!==false || !id(event.id,'evt_') ||
      (event.account && event.account!==config.account))return out(400,'Événement test attendu');
    if(!GOOD.has(event.type))return out(200,'Ignoré');
    const mini=event.data?.object;
    if(!id(mini?.id,'cs_test_') || mini.object!=='checkout.session' || mini.livemode!==false)return out(400,'Session test attendue');
    if(mini.payment_status!=='paid')return out(200,'En attente');
    try {
      const session=await stripe.session(mini.id);
      if(session?.payment_link!==entry.link)return out(200,'Hors pilote');
      if(!validSession(session,mini.id) || !id(session.payment_intent,'pi_') ||
        session.payment_intent!==mini.payment_intent)return out(422,'Panier non conforme');
      if(session.customer_details?.email?.toLowerCase()!==config.testTo.toLowerCase())return out(200,'Destinataire hors recette');
      const p=await stripe.payment(session.payment_intent);
      if(p?.id!==session.payment_intent || !validPayment(p))return out(200,'Paiement non livrable');
      const key=scope+'intent:'+p.id;
      const previous=await state.get(key);
      if(previous)return out(200,'Déjà pris en charge');
      const file=await storage.read(entry.path);
      if(file?.digest!==entry.sha256)return out(503,'Archive non vérifiée');
      const token=randomBytes(32).toString('base64url');
      const rec={pid:p.id, sid:session.id, expires:clock()+days, state:'sending', price:entry.price, sha256:entry.sha256};
      // Single atomic writer. Keep the intent marker indefinitely. An ambiguous
      // provider result requires reconciliation; never retry the send automatically.
      if(!await state.reserve(key,rec))return out(200,'Déjà pris en charge');
      try{
        await state.put(scope+'download:'+token,rec,days);
        const url=new URL('/api/telecharger',config.origin);url.searchParams.set('cle',token);
        await mailer.send({from:FROM,to:config.testTo,replyTo:'ateliers@levif-art.fr',
          subject:'[TEST] Ateliers LEVIF : votre téléchargement',
          text:'Bonjour,\n\nVoici votre archive de recette FLUX / YOSSI :\n'+url.href+'\n\nCe lien de test expire après 7 jours. Aucun paiement réel.\n\nAteliers LEVIF'},p.id);
        await state.put(key,{...rec,state:'sent'});
      }catch{log('mail_reconciliation_required'); return out(503,'Envoi à vérifier');}
      return out(200,'Livraison prise en charge');
    }catch{log('delivery_retryable_error');return out(503,'Indisponible');}
  }
  async function download(req) {
    if(!ready) return out(503,'Recette désactivée');
    if(req.method!=='GET')return out(405,'GET requis');
    const token=new URL(req.url).searchParams.get('cle');
    if(!/^[A-Za-z0-9_-]{43}$/.test(token||''))return out(404,'Lien invalide ou expiré');
    try {
      const rec=await state.get(scope+'download:'+token);
      if(!rec || rec.expires<=clock() || rec.price!==entry.price || rec.sha256!==entry.sha256)
        return out(404,'Lien invalide ou expiré');
      const p=await stripe.payment(rec.pid);
      if(p?.id!==rec.pid || !validPayment(p))return out(404,'Lien invalide ou expiré');
      const file=await storage.read(entry.path);
      if(file?.digest!==rec.sha256)return out(503,'Archive indisponible');
      const response=out(200,file.bytes);
      response.headers.set('content-type','application/zip');
      response.headers.set('content-disposition','attachment; filename="LEVIF-RECETTE.zip"');
      return response;
    }catch{log('download_retryable_error');return out(503,'Indisponible');}
  }
  return {webhook,download};
}
