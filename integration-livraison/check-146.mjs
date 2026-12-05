import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {parseBundle} from './lib/bundle.mjs';
import {bundleHash} from './lib/direct-runtime.mjs';
import {direct} from './lib/direct.mjs';
const b=readFileSync(process.argv[2]);
const mapped=JSON.parse(readFileSync(process.argv[3]));
const c=parseBundle(b,bundleHash);
const root='https://recette.vercel.app',session='cs_test_bundle_levif',paid='pi_bundle_levif';
const account='acct_mock_catalogue', cookieKey='do-not-use-in-deployment-just-a-mock-key';
let tested=0;
for(const saved of Object.values(mapped)){
 const e=c.sku(saved.sku);assert.equal(e.link,saved.payment_link_id);assert.equal(e.price,saved.stripe_price_id);
 const fixture={id:session,object:'checkout.session',status:'complete',payment_status:'paid',livemode:false,payment_link:e.link,
  mode:'payment',created:Math.floor(Date.now()/1000),payment_intent:paid,currency:'eur',amount_total:e.amount,amount_subtotal:e.amount,
  line_items:{has_more:false,data:[{quantity:1,amount_total:e.amount,amount_subtotal:e.amount,price:{id:e.price,unit_amount:e.amount,currency:'eur'}}]}};
 const app=direct({config:{enabled:true,account,cookieKey,origin:root},catalogue:async()=>c,stripe:{
  link:async id=>({id,active:true,livemode:false,url:'https://buy.stripe.com/test_bundleLEViF',after_completion:{type:'redirect',redirect:{url:root+'/api/retour-livraison?session_id={CHECKOUT_SESSION_ID}'}}}),
  session:async()=>fixture,payment:async()=>({id:paid,status:'succeeded',livemode:false,currency:'eur',amount_received:e.amount,
   latest_charge:{paid:true,captured:true,refunded:false,amount_refunded:0,disputed:false,payment_intent:paid}})}});
 const start=await app.start(new Request(root+'/api/acheter-test?sku='+e.sku,{method:'POST',headers:{origin:root}}));
 assert.equal(start.status,303);fixture.client_reference_id=new URL(start.headers.get('location')).searchParams.get('client_reference_id');
 const headers={cookie:start.headers.get('set-cookie').split(';')[0]};
 const req=()=>new Request(root+'/api/telecharger?session_id='+session,{headers});
 const file=await app.download(req());assert.equal(file.status,200);
 assert.equal(createHash('sha256').update(Buffer.from(await file.arrayBuffer())).digest('hex'),saved.sha256);
 assert.equal(file.headers.get('content-disposition'),'attachment; filename="'+e.sku+'.zip"');
 fixture.line_items.data[0].price.id='price_wrong_other';assert.equal((await app.download(req())).status,404);
 tested++;
}
assert.equal(tested,146);assert.equal(c.sku('flux-outil-f29'),undefined);
console.log('146 bons ZIP vérifiés, 146 tentatives de mauvais produit rejetées.');
