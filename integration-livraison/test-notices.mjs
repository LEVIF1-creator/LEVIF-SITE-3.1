import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHmac} from 'node:crypto';
import {direct} from './lib/direct.mjs';
import {createJournal} from './lib/journal.mjs';
const origin='https://recette.vercel.app', secret='whsec_not_a_real_secret12345', account='acct_mock_catalogue';
const sku='flux-outil-ping',pl='plink_testpilot',pid='pi_testreceipt',sid='cs_test_bundle_levif';
const now=1998990000;
function run(){
 const journal=new Map();const ops=[];
 const prd={sku,link:pl,price:'price_testpilot',amount:3900,sha256:'f'.repeat(64)};
 const fixture={id:sid,object:'checkout.session',status:'complete',payment_status:'paid',livemode:false,payment_link:pl,
  mode:'payment',created:now,payment_intent:pid,currency:'eur',amount_total:3900,amount_subtotal:3900,
  line_items:{has_more:false,data:[{quantity:1,amount_total:3900,amount_subtotal:3900,price:{id:prd.price,unit_amount:3900,currency:'eur'}}]}};
 const p={id:pid,status:'succeeded',livemode:false,amount_received:3900,currency:'eur',
  latest_charge:{paid:true,captured:true,refunded:false,amount_refunded:0,disputed:false,payment_intent:pid}};
 const base='https://test.private.blob.vercel-storage.com';
 const sdk={
   async put(path,b,opt){assert.equal(b,'{}');assert.equal(opt.access,'private');assert.equal(opt.ttlDays,7);assert.equal(opt.allowOverwrite,false);
     assert.equal(opt.addRandomSuffix,false);ops.push('put');if(journal.has(path))throw Error('exists');
     const r={pathname:path,url:base+'/'+path,size:2,uploadedAt:new Date(now*1000)};journal.set(path,r);return r;},
   async head(path){ops.push('head');return journal.get(path);},
   async list({prefix,limit}){assert.equal(limit,20);return {blobs:[...journal.values()].filter(x=>x.pathname.startsWith(prefix))};}};
 const catalogue={sku:s=>s===sku?prd:undefined,link:l=>l===pl?prd:undefined,read:e=>({bytes:Buffer.from('test'),digest:e.sha256})};
 const app=direct({config:{enabled:true,account,cookieKey:'not-used-outside-tests-1234567890',origin,webhookSecret:secret},
   catalogue:async()=>catalogue,clock:()=>now,journal:createJournal('token_only_in_testing',base,sdk),stripe:{
    link:async id=>({id,active:true,livemode:false,url:'https://buy.stripe.com/test_someStripeBasket',
      after_completion:{type:'redirect',redirect:{url:origin+'/api/retour-livraison?session_id={CHECKOUT_SESSION_ID}'}}}),
    session:async()=>fixture,payment:async()=>p}});
 async function start(){
   const x=await app.start(new Request(origin+'/api/acheter-test?sku='+sku,{method:'POST',headers:{origin}}));assert.equal(x.status,303);
   fixture.client_reference_id=new URL(x.headers.get('location')).searchParams.get('client_reference_id');
   return x.headers.get('set-cookie').split(';')[0];
 }
 function notify({kind='checkout.session.completed',eventid='evt_sample001',key=secret,stamp=now,real=false,eventAccount=account,ref=fixture.client_reference_id}={}){
   const raw=JSON.stringify({object:'event',id:eventid,livemode:real,account:eventAccount,type:kind,data:{object:{
    object:'checkout.session',id:sid,livemode:real,payment_status:fixture.payment_status,client_reference_id:ref}}});
   const signed=createHmac('sha256',key).update(stamp+'.'+raw).digest('hex');
   return app.webhook(new Request(origin+'/api/stripe-livraison',{method:'POST',body:raw,headers:{'stripe-signature':'t='+stamp+',v1='+signed}}));
 }
 const recover=cookie=>app.recover(new Request(origin+'/api/mes-telechargements',{headers:{cookie}}));
 const dl=cookie=>app.download(new Request(origin+'/api/telecharger?session_id='+sid,{headers:{cookie}}));
 return {ops,journal,fixture,p,start,notify,recover,dl};
}
test('fermer Stripe avant le retour : un événement vérifié permet la reprise dans le même navigateur',async()=>{
 const x=run();const c=await x.start();assert.match(await(await x.recover(c)).text(),/Aucun achat retrouvé/);
 assert.equal((await x.notify()).status,200);assert.equal(x.journal.size,1);
 assert.match(await(await x.recover(c)).text(),/Vérifier le téléchargement 1/);assert.equal((await x.dl(c)).status,200);
});
test('un autre navigateur ne peut pas retrouver ou télécharger le fichier',async()=>{
 const x=run();const c=await x.start();await x.notify();const prior=x.fixture.client_reference_id;const imposteur=await x.start();x.fixture.client_reference_id=prior;
 assert.notEqual(imposteur,c);assert.match(await(await x.recover(imposteur)).text(),/Aucun achat retrouvé/);
 assert.equal((await x.dl(imposteur)).status,404);
});
test('signature fausse, ancienne, autre compte ou production : refus avant écriture',async()=>{
 const x=run();await x.start();
 for(const opt of [{key:'fake'},{stamp:now-301},{real:true},{eventAccount:'acct_different'}])assert.equal((await x.notify(opt)).status,400);
 assert.equal(x.journal.size,0);
});
test('événement payé mais référence liée à un autre achat : pas d’index',async()=>{
 const x=run();await x.start();
 const old=x.fixture.client_reference_id;await x.start();await x.notify({ref:old});assert.equal(x.journal.size,0);
});
test('encaissement en attente : aucune livraison ; confirmation différée et rejeu : une seule entrée',async()=>{
 const x=run();const c=await x.start();x.fixture.payment_status='unpaid';await x.notify();
 assert.equal(x.journal.size,0);assert.equal((await x.dl(c)).status,404);
 x.fixture.payment_status='paid';
 await Promise.all([x.notify({kind:'checkout.session.async_payment_succeeded'}),x.notify({eventid:'evt_sample002'})]);
 assert.equal(x.journal.size,1);assert.deepEqual(x.ops.sort(),['head','put','put']);assert.equal((await x.dl(c)).status,200);
});
test('un remboursement révoque le fichier même si le journal annonce un achat',async()=>{
 const x=run();const c=await x.start();await x.notify();
 x.p.latest_charge.amount_refunded=3900;x.p.latest_charge.refunded=true;
 assert.equal((await x.dl(c)).status,404);
});
