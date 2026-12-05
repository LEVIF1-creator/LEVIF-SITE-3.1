import {createHmac,randomBytes,timingSafeEqual} from 'node:crypto';
const cookie='__Host-levif-achat';
const week=604800;
const valid=(s,re)=>typeof s==='string'&&re.test(s);
const eq=(a,b)=>typeof a==='string'&&typeof b==='string'&&a.length===b.length&&
  timingSafeEqual(Buffer.from(a,'ascii'),Buffer.from(b,'ascii'));
const sidRe=/^cs_test_[a-zA-Z0-9_]{5,118}$/;
const payRe=/^pi_[a-zA-Z0-9_]{5,125}$/;
const nonceRe=/^[a-zA-Z0-9_-]{43}$/;
const headers={'cache-control':'private, no-store','referrer-policy':'no-referrer',
  'x-content-type-options':'nosniff','x-robots-tag':'noindex, nofollow'};
const reply=(status,body,extra={})=>new Response(body,{status,headers:{...headers,...extra}});
function page(status,title,text,action=''){
  return reply(status,`<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${title} | LEVIF</title><style>
body{margin:0;background:#eef3ed;color:#153a2b;font:1rem/1.6 system-ui,sans-serif} main{max-width:37rem;margin:10vh auto;padding:1.75rem;background:white;border-radius:1.25rem}h1{line-height:1.15}a,button{display:inline-block;padding:.65rem 1rem;background:#135941;border:0;border-radius:.6rem;color:white;font:inherit} @media(max-width:640px){main{margin:8vh 1rem}}
</style></head><body><main><p>LEVIF · TEST</p><h1>${title}</h1><p>${text}</p>${action}</main></body></html>`,{
'content-type':'text/html; charset=utf-8','content-security-policy':"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"});
}
export function direct({config:c,stripe,storage,clock=()=>Math.floor(Date.now()/1000),random=()=>randomBytes(32).toString('base64url')}){
  const closed=()=>page(503,'Téléchargement de test fermé','Aucun paiement ni téléchargement de test n’est disponible pour l’instant.');
  const denied=()=>page(404,'Téléchargement indisponible','Rouvre la page de retour Stripe dans le même navigateur que celui utilisé pour l’achat.');
  const failure=()=>page(503,'Vérification indisponible','Réessaie sur cette page dans quelques instants. Ne paie pas une seconde fois.');
  const isReady=c.enabled===true && valid(c.account,/^acct_[a-zA-Z0-9_]{5,128}$/) &&
    valid(c.price,/^price_[a-zA-Z0-9_]{5,128}$/) && valid(c.link,/^plink_[a-zA-Z0-9_]{5,128}$/) &&
    valid(c.sha256,/^[a-f0-9]{64}$/) && typeof c.cookieKey==='string' && c.cookieKey.length>=25 &&
    Number.isSafeInteger(c.amount) && c.amount>0 && c.origin;
  const nonce=r=>{const values=(r.headers.get('cookie')||'').split(';').map(x=>x.trim()).filter(x=>x.startsWith(cookie+'='));
    const v=values.length===1?values[0].slice(cookie.length+1):null;return valid(v,nonceRe)?v:null;};
  const reference=n=>createHmac('sha256',c.cookieKey).update('levif-direct-v1|'+c.account+'|'+c.link+'|'+n).digest('base64url');
  function expectedReturn(){return c.origin+'/api/retour-livraison?session_id={CHECKOUT_SESSION_ID}';}
  async function start(req){
    if(!isReady)return closed();
    if(req.method!=='POST'||req.headers.get('origin')!==c.origin||new URL(req.url).origin!==c.origin)
      return reply(403,'Requête refusée');
    try{
      const link=await stripe.link(c.link);
      const target=new URL(link?.url||'');
      if(link?.id!==c.link||link.active!==true||link.livemode!==false||
         link.after_completion?.type!=='redirect'||link.after_completion?.redirect?.url!==expectedReturn()||
         target.origin!=='https://buy.stripe.com'||target.username||target.password||target.search||target.hash||
         !/^\/test_[a-zA-Z0-9]+$/.test(target.pathname))return closed();
      const zip=await storage.read();
      if(zip?.digest!==c.sha256)return failure();
      const n=nonce(req)||random();target.searchParams.set('client_reference_id',reference(n));
      return reply(303,null,{location:target.href,'set-cookie':cookie+'='+n+'; Path=/; Max-Age='+week+'; Secure; HttpOnly; SameSite=Lax'});
    }catch{return failure();}
  }
  async function check(req){
    const u=new URL(req.url), ids=u.searchParams.getAll('session_id'), n=nonce(req);
    if(u.origin!==c.origin||ids.length!==1||!valid(ids[0],sidRe)||!n)return {};
    const sid=ids[0], s=await stripe.session(sid);
    if(s?.id!==sid||s.object!=='checkout.session'||s.livemode!==false||
       s.payment_link!==c.link||s.mode!=='payment'||!valid(s.client_reference_id,nonceRe)||
       !eq(s.client_reference_id,reference(n))||!Number.isSafeInteger(s.created)||
       s.created>clock()+300||clock()-s.created>=week)return {};
    const lines=s.line_items, x=lines?.data?.[0];
    if(s.currency!=='eur'||s.amount_total!==c.amount||s.amount_subtotal!==c.amount||lines?.has_more!==false||
       !Array.isArray(lines.data)||lines.data.length!==1||x?.quantity!==1||x?.price?.id!==c.price||
       x.price.currency!=='eur'||x.price.unit_amount!==c.amount||x.amount_total!==c.amount||x.amount_subtotal!==c.amount)return {};
    if(s.status==='complete'&&s.payment_status==='unpaid')return {pending:true,sid};
    if(s.status!=='complete'||s.payment_status!=='paid'||!valid(s.payment_intent,payRe))return {};
    const p=await stripe.payment(s.payment_intent), a=p?.latest_charge;
    return p?.id===s.payment_intent&&p.status==='succeeded'&&p.livemode===false&&p.amount_received===c.amount&&p.currency==='eur'&&
      a?.paid===true&&a.captured===true&&a.refunded===false&&a.amount_refunded===0&&a.disputed===false&&a.payment_intent===p.id?
      {paid:true,sid}:{};
  }
  async function finish(req,file){
    if(!isReady)return closed();
    if(req.method!=='GET')return reply(405,'GET requis');
    try{
      const s=await check(req);
      if(s.pending&&!file)return page(202,'Paiement en attente','Stripe n’a pas encore confirmé le paiement. Garde cette page et actualise-la quand le paiement est confirmé.',
        '<a href="/api/retour-livraison?session_id='+s.sid+'">Vérifier à nouveau</a>');
      if(!s.paid)return denied();
      if(!file)return page(200,'Ton téléchargement est prêt','Paiement de test confirmé. Tu peux récupérer le fichier directement ici.',
        '<a href="/api/telecharger?session_id='+s.sid+'">Télécharger le ZIP de test</a>');
      const zip=await storage.read();
      if(zip?.digest!==c.sha256)return failure();
      return reply(200,zip.bytes,{'content-type':'application/zip','content-disposition':'attachment; filename="LEVIF-RECETTE.zip"'});
    }catch{return failure();}
  }
  return {start,success:req=>finish(req,false),download:req=>finish(req,true)};
}
