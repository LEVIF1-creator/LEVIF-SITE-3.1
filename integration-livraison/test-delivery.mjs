import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {sign,FROM} from './lib/delivery.mjs';
import {setup} from './lib/runtime.mjs';
const zip=Buffer.from('UEsDBBQAAAAIADlohV11rHcfUQAAAE8AAAANAAAATElTRVotTU9JLnR4dHMsSc3JTC0qVvBxDfN043IsSs7ILEtVSElVKEpNTi0pSVVw8wmNUNBXiPQPDvbU43IsTS7NUyhIzEzNTc0rUcjLVEhMzkgsUSg6vDI1R48LAFBLAQIUAxQAAAAIADlohV11rHcfUQAAAE8AAAANAAAAAAAAAAAAAACAAQAAAABMSVNFWi1NT0kudHh0UEsFBgAAAAABAAEAOwAAAHwAAAAAAA==','base64');
const sha=createHash('sha256').update(zip).digest('hex');
const webhook='https://levif-recette.vercel.app/api/stripe-livraison';
const sid='cs_test_levif_test', pid='pi_levif_test', link='plink_levif_pilot', price='price_levif_pilot';
const secret='whsec_testing_no_stripe';
const inbox='ateliers@levif-art.fr';
function fixture(overrides={}) {
  const env={VERCEL_ENV:'preview',DELIVERY_TEST_ENABLED:'yes',
      DELIVERY_BLOB_ORIGIN:'https://abc.private.blob.vercel-storage.com',
      UPSTASH_REDIS_REST_URL:'https://mylevif.upstash.io',
      DELIVERY_SITE_ORIGIN:'https://levif-recette.vercel.app', DELIVERY_WEBHOOK_SECRET:secret,
      DELIVERY_STRIPE_ACCOUNT:"acct_sandbox_mock_levif",DELIVERY_STRIPE_KEY:'rk_test_fixtureonly0000', BLOB_READ_WRITE_TOKEN:'fakeblob',
      UPSTASH_REDIS_REST_TOKEN:'fakeredis',DELIVERY_RESEND_API_KEY:'re_fixtureonly0000',DELIVERY_TEST_TO:inbox,
      DELIVERY_PRICE_ID:price,DELIVERY_PAYMENT_LINK_ID:link,DELIVERY_ZIP_SHA256:sha,DELIVERY_PRICE_CENTS:'2900',...overrides};
  const calls={mail:[],fetch:[]}; const db=new Map();
  const data={session:{id:sid,object:'checkout.session',livemode:false,mode:'payment',status:'complete',payment_status:'paid',
    payment_link:link,currency:'eur',amount_total:2900,amount_subtotal:2900,payment_intent:pid,customer_details:{email:inbox},
    line_items:{has_more:false,data:[{quantity:1,amount_total:2900,amount_subtotal:2900,price:{id:price,unit_amount:2900,currency:'eur'}}]}},
   payment:{id:pid,status:'succeeded',livemode:false,amount_received:2900,currency:'eur',
    latest_charge:{paid:true,captured:true,refunded:false,amount_refunded:0,disputed:false,payment_intent:pid}},
    file:zip, account:'acct_sandbox_mock_levif', providerFail:false};
  const http=async (target,options)=>{
    const u=new URL(target); calls.fetch.push(u.hostname);
    if(u.hostname==='api.stripe.com'){
      assert.equal(options.headers.authorization,'Bearer rk_test_fixtureonly0000');
      if(u.pathname==='/v1/account')return Response.json({id:data.account});
      if(u.pathname===`/v1/checkout/sessions/${sid}`&&u.searchParams.get('expand[]')==='line_items')return Response.json(data.session);
      if(u.pathname===`/v1/payment_intents/${pid}`&&u.searchParams.get('expand[]')==='latest_charge')return Response.json(data.payment);
    }
    if(u.hostname==='mylevif.upstash.io'){
      assert.equal(options.headers.authorization,'Bearer fakeredis');
      const [cmd,key,val,mode,ttl]=JSON.parse(options.body);
      if(cmd==='GET')return Response.json({result:db.get(key)??null});
      assert.equal(cmd,'SET');if(mode==='EX')assert.equal(ttl,7*86400);
      if(mode==='NX'&&db.has(key))return Response.json({result:null});
      db.set(key,val);return Response.json({result:'OK'});
    }
    if(u.hostname==='abc.private.blob.vercel-storage.com'&&u.pathname==='/pilot/levif-recette.zip'){
      assert.equal(options.headers.authorization,'Bearer fakeblob');
      return new Response(data.file);
    }
    if(u.hostname==='api.resend.com'&&u.pathname==='/emails'){
      assert.equal(options.headers.authorization,'Bearer re_fixtureonly0000');
      assert.equal(options.headers['idempotency-key'],'levif-delivery-test/acct_sandbox_mock_levif/'+pid);
      const msg=JSON.parse(options.body);calls.mail.push(msg);
      if(data.providerFail)throw Error('Mail API result unknown');
      return Response.json({id:'msg_resend_mock'});
    }
    throw Error('Unexpected mocked route');
  };
  const app=setup(env,http);
  function event({type='checkout.session.completed',eventid='evt_pilot',paid='paid',livemode=false,key=secret,delta=0}={}) {
    const raw=JSON.stringify({object:'event',id:eventid,livemode,type,data:{object:{id:sid,object:'checkout.session',livemode,payment_intent:pid,payment_status:paid}}});
    const t=Math.floor(Date.now()/1000)+delta;
    return app.webhook(new Request(webhook,{method:'POST',body:raw,headers:{'stripe-signature':'t='+t+',v1='+sign(raw,key,t)}}));
  }
  const download=()=>app.download(new Request(calls.mail[0].text.match(/https:\/\/[^\s]+/)[0]));
  return {app,data,calls,db,event,download};
}
test('achat test signé → e-mail Ateliers → téléchargement ZIP à la bonne empreinte',async()=>{
  const f=fixture();assert.equal((await f.event()).status,200);
  assert.equal(f.calls.mail.length,1);assert.equal(f.calls.mail[0].from,FROM);
  assert.deepEqual(f.calls.mail[0].to,[inbox]);assert.equal(f.calls.mail[0].reply_to,inbox);
  const r=await f.download();assert.equal(r.status,200);assert.equal(r.headers.get('cache-control'),'private, no-store');
  assert.deepEqual(Buffer.from(await r.arrayBuffer()),zip);
});
test('les rejeux simultanés et les événements distincts ne doublent pas le mail',async()=>{
  const f=fixture();await Promise.all(Array.from({length:8},(_,i)=>f.event({eventid:'evt_try'+i})));assert.equal(f.calls.mail.length,1);
});
test('paiement différé : mail uniquement après confirmation',async()=>{
  const f=fixture();await f.event({paid:'unpaid'});await f.event({type:'checkout.session.async_payment_failed'});
  assert.equal(f.calls.mail.length,0);await f.event({type:'checkout.session.async_payment_succeeded'});assert.equal(f.calls.mail.length,1);
});
test('signatures invalides et anciennes, mode réel, déploiement production refusés',async()=>{
  const f=fixture();assert.equal((await f.event({key:'bad'})).status,400);
  assert.equal((await f.event({delta:-301})).status,400);
  assert.equal((await f.event({livemode:true})).status,400);assert.equal(f.calls.fetch.length,0);
  assert.equal((await fixture({VERCEL_ENV:'production'}).event()).status,503);
  assert.equal((await fixture({DELIVERY_TEST_ENABLED:'no'}).event()).status,503);
});
test('autre prix, même lien : refus ; autre lien, ignoré',async()=>{
  const f=fixture();f.data.session.line_items.data[0].price.id='price_other';assert.equal((await f.event()).status,422);
  f.data.session.payment_link='plink_other';assert.equal(await (await f.event()).text(),'Hors pilote');assert.equal(f.calls.mail.length,0);
});
test('boîte destinataire hors recette ignorée et mauvais compte Stripe bloqué',async()=>{
  const f=fixture();f.data.session.customer_details.email='other@example.test';
  assert.equal(await (await f.event()).text(),'Destinataire hors recette');assert.equal(f.calls.mail.length,0);
  const g=fixture();g.data.account='acct_wrong';assert.equal((await g.event()).status,503);assert.equal(g.calls.mail.length,0);
});
test('ZIP altéré refusé et retry autorisé avant l’envoi',async()=>{
  const f=fixture();f.data.file=Buffer.concat([zip,Buffer.from('x')]);assert.equal((await f.event()).status,503);assert.equal(f.calls.mail.length,0);
  f.data.file=zip;assert.equal((await f.event()).status,200);assert.equal(f.calls.mail.length,1);
});
test('expiration, remboursement total ou partiel et contestation bloquent le téléchargement',async()=>{
  const f=fixture();await f.event();f.data.payment.latest_charge.amount_refunded=1;
  assert.equal((await f.download()).status,404);f.data.payment.latest_charge.amount_refunded=2900;
  assert.equal((await f.download()).status,404);f.data.payment.latest_charge.amount_refunded=0;
  f.data.payment.latest_charge.disputed=true;assert.equal((await f.download()).status,404);f.data.payment.latest_charge.disputed=false;
  for(const [k,v] of f.db) if(k.includes(':download:'))f.db.set(k,JSON.stringify({...JSON.parse(v),expires:1}));
  assert.equal((await f.download()).status,404);
});
test('Envoi incertain : aucune relance automatique et pas de doublon',async()=>{
  const f=fixture();f.data.providerFail=true;assert.equal((await f.event()).status,503);
  f.data.providerFail=false;assert.equal((await f.event()).status,200);assert.equal(f.calls.mail.length,1);
});

test('ne démarre pas sans clé Resend de test configurée',async()=>{
  for(const key of ['', 'mot-de-passe-de-boite']){
    const f=fixture({DELIVERY_RESEND_API_KEY:key});
    assert.equal((await f.event()).status,503);assert.equal(f.calls.fetch.length,0);
  }
});
