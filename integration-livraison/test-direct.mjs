import {test} from 'node:test';
import assert from 'node:assert/strict';
import {setupDirect} from './lib/direct-runtime.mjs';
import {createHash} from 'node:crypto';
const base='https://recette.vercel.app', account='acct_dedicated_preview', link='plink_preview001', price='price_preview001', pid='pi_paidpilot01', sid='cs_test_checkout01';
const key='rk_test_Fixture000000000';
const bytes=Buffer.from('504b0304'+'00'.repeat(32),'hex');
function pack(file,entries){
  const header=Buffer.from(JSON.stringify(entries));const len=Buffer.alloc(4);len.writeUInt32BE(header.length);
  return Buffer.concat([Buffer.from('LEVIFPK1'),len,header,file]);
}
const digest=createHash('sha256').update(bytes).digest('hex');
const sku='flux-outil-ping';
const bundle=pack(bytes,[{sku,link,price,amount:3900,offset:0,length:bytes.length,sha256:digest,provisional:false}]);
const bundleSha=createHash('sha256').update(bundle).digest('hex');
function system(extra={}){
  const env={VERCEL_ENV:'preview',DELIVERY_TEST_ENABLED:'yes',DELIVERY_BLOB_ORIGIN:'https://demo.private.blob.vercel-storage.com',
    DELIVERY_SITE_ORIGIN:base,DELIVERY_STRIPE_KEY:key,DELIVERY_STRIPE_ACCOUNT:account,DELIVERY_PRICE_ID:price,
    DELIVERY_PAYMENT_LINK_ID:link,DELIVERY_ZIP_SHA256:digest,DELIVERY_PRICE_CENTS:'3900',BLOB_READ_WRITE_TOKEN:'mock-storage',...extra};
  const linkData={id:link,livemode:false,active:true,currency:'eur',allow_promotion_codes:false,automatic_tax:{enabled:false},shipping_options:[],url:'https://buy.stripe.com/test_testId000',
    after_completion:{type:'redirect',redirect:{url:base+'/api/retour-livraison?session_id={CHECKOUT_SESSION_ID}'}}};
  const session={id:sid,object:'checkout.session',status:'complete',payment_status:'paid',livemode:false,payment_link:link,
    mode:'payment',created:Math.floor(Date.now()/1000),payment_intent:pid,currency:'eur',amount_total:3900,amount_subtotal:3900,
    line_items:{has_more:false,data:[{quantity:1,amount_total:3900,amount_subtotal:3900,price:{id:price,unit_amount:3900,currency:'eur'}}]}};
  const payment={id:pid,status:'succeeded',livemode:false,currency:'eur',amount_received:3900,
    latest_charge:{paid:true,captured:true,refunded:false,amount_refunded:0,disputed:false,payment_intent:pid}};
  const stripeLines={has_more:false,data:[{quantity:1,adjustable_quantity:null,currency:'eur',amount_total:3900,amount_subtotal:3900,amount_discount:0,amount_tax:0,
    price:{id:price,currency:'eur',unit_amount:3900,active:true,livemode:false,type:'one_time',billing_scheme:'per_unit',custom_unit_amount:null,transform_quantity:null}}]};
  const data={session,payment,linkData,stripeLines,account,bytes:bundle};
  const calls=[];
  const mock=async (req,o)=>{
    const u=new URL(req);calls.push(u);
    if(u.hostname==='api.stripe.com'){
      assert.equal(o.headers.authorization,'Bearer '+key);
      if(u.pathname==='/v1/account')return Response.json({id:data.account});
      if(u.pathname==='/v1/payment_links/'+link)return Response.json(linkData);
      if(u.pathname==='/v1/payment_links/'+link+'/line_items' && u.searchParams.get('limit')==='2')return Response.json(data.stripeLines);
      if(u.pathname==='/v1/checkout/sessions/'+sid && u.searchParams.get('expand[]')==='line_items')return Response.json(session);
      if(u.pathname==='/v1/payment_intents/'+pid && u.searchParams.get('expand[]')==='latest_charge')return Response.json(payment);
    }
    if(u.hostname==='demo.private.blob.vercel-storage.com'&&u.pathname==='/catalogue-direct-v1.levifpack'){
      assert.equal(o.headers.authorization,'Bearer mock-storage');
      return new Response(data.bytes);
    }
    throw Error('Route externe inattendue');
  };
  const app=setupDirect(env,mock,bundleSha,1);
  const start=(origin=base)=>app.start(new Request(base+'/api/acheter-test?sku='+sku,{method:'POST',headers:{origin}}));
  async function begin(){
    const a=await start(); assert.equal(a.status,303); const t=new URL(a.headers.get('location'));
    const h=a.headers.get('set-cookie'); assert.match(h,/HttpOnly; SameSite=Lax/);
    session.client_reference_id=t.searchParams.get('client_reference_id');
    return [h.split(';')[0],t];
  }
  const receipt=(h,id=sid)=>new Request(base+'/api/retour-livraison?session_id='+id,{headers:{cookie:h}});
  return {app,data,calls,start,begin,receipt};
}
test('Acheter → lien Stripe test → retour → téléchargement direct sans e-mail',async()=>{
  const f=system();const [cookie,target]=await f.begin();
  assert.equal(target.origin,'https://buy.stripe.com'); assert.match(target.pathname,/^\/test_/);
  const r=await f.app.success(f.receipt(cookie)); assert.equal(r.status,200);assert.match(await r.text(),/Télécharger le ZIP/);
  const d=await f.app.download(f.receipt(cookie)); assert.equal(d.status,200);assert.equal(d.headers.get('cache-control'),'private, no-store');
  assert.deepEqual(Buffer.from(await d.arrayBuffer()),bytes);
  assert.ok(f.calls.every(u=>u.hostname==='api.stripe.com'||u.hostname==='demo.private.blob.vercel-storage.com'));
});
test('N’ouvre pas la recette si les ventes ne sont pas explicitement activées en Preview',async()=>{
  for(const env of [{VERCEL_ENV:'production'},{DELIVERY_TEST_ENABLED:'no'},{DELIVERY_STRIPE_KEY:'rk_live_fixture00'}]){
    const f=system(env);assert.equal((await f.start()).status,503);assert.equal(f.calls.length,0);
  }
});
test('Refuse une session copiée dans un autre navigateur',async()=>{
  const f=system();await f.begin();
  for(const cookie of ['', '__Host-levif-achat='+'A'.repeat(43)]){
    assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  }
});
test('Ne propose pas de payer si Stripe ne revient pas sur la bonne page',async()=>{
  const f=system();f.data.linkData.after_completion.redirect.url='https://ailleurs.invalid';
  assert.equal((await f.start()).status,503);
});
test('Ne passe jamais vers un lien Stripe réel ou un autre hôte',async()=>{
  const f=system();f.data.linkData.url='https://buy.stripe.com/non_test01';assert.equal((await f.start()).status,503);
  f.data.linkData.url='https://buy.stripe.com.example/test_testId000';assert.equal((await f.start()).status,503);
});
test('Ne livre pas sur un paiement différé ou annulé',async()=>{
  const f=system();const [cookie]=await f.begin();
  f.data.session.payment_status='unpaid'; assert.equal((await f.app.success(f.receipt(cookie))).status,202);
  assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  f.data.session.status='expired';assert.equal((await f.app.success(f.receipt(cookie))).status,404);
});
test('Vérifie prix, montant, paiement et bon compte',async()=>{
  const f=system();const [cookie]=await f.begin();
  f.data.session.line_items.data[0].price.id='price_other';assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  f.data.session.line_items.data[0].price.id=price;
  f.data.session.amount_total=3899;assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  f.data.session.amount_total=3900;f.data.payment.amount_received=1;assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  const g=system();g.data.account='acct_wrong';assert.equal((await g.start()).status,503);
});
test('Révoque après remboursement partiel, total ou contestation, même après affichage de la page',async()=>{
  const f=system();const [cookie]=await f.begin(); assert.equal((await f.app.success(f.receipt(cookie))).status,200);
  f.data.payment.latest_charge.amount_refunded=1;assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  f.data.payment.latest_charge.amount_refunded=3900;assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  f.data.payment.latest_charge.amount_refunded=0;f.data.payment.latest_charge.disputed=true;
  assert.equal((await f.app.download(f.receipt(cookie))).status,404);
});
test('Fichier privé absent ou altéré : pas de départ, pas de téléchargement',async()=>{
  const good=system();const [cookie]=await good.begin();const f=system();f.data.session.client_reference_id=good.data.session.client_reference_id; f.data.bytes=Buffer.concat([bundle,Buffer.from('altération')]);
  assert.equal((await f.start()).status,503);assert.equal((await f.app.download(f.receipt(cookie))).status,503);
});
test('Lien expiré, session ambiguë et origine étrangère refusés',async()=>{
  const f=system();const [cookie]=await f.begin(); f.data.session.created-=604800;
  assert.equal((await f.app.download(f.receipt(cookie))).status,404);
  assert.equal((await f.app.download(f.receipt(cookie,sid+'&session_id='+sid))).status,404);
  assert.equal((await f.start('https://faux.example')).status,403);
});
test('Stripe : aucun départ si le produit ou le prix du lien dévie du catalogue',async()=>{
  for(const edit of [
    d=>{d.stripeLines.data[0].price.id='price_other';},
    d=>{d.stripeLines.data[0].price.unit_amount=3899;},
    d=>{d.stripeLines.data[0].price.type='recurring';},
    d=>{d.stripeLines.data[0].price.active=false;},
    d=>{d.stripeLines.data[0].price.livemode=true;},
    d=>{d.stripeLines.data[0].price.custom_unit_amount={};},
    d=>{d.stripeLines.data[0].currency='usd';},
    d=>{d.stripeLines.data[0].quantity=2;},
    d=>{d.stripeLines.data[0].adjustable_quantity={enabled:true};},
    d=>{d.stripeLines.data[0].amount_total=3800;},
    d=>{d.stripeLines.has_more=true;},
    d=>{d.stripeLines.data.push(d.stripeLines.data[0]);},
    d=>{d.stripeLines.data=[];},
    d=>{d.stripeLines=null;},
    d=>{d.linkData.allow_promotion_codes=true;},
    d=>{d.linkData.automatic_tax.enabled=true;},
    d=>{d.linkData.optional_items=[{}];},
    d=>{d.linkData.shipping_options=[{}];},
  ]){
    const f=system();edit(f.data);
    const r=await f.start();
    assert.equal(r.status,503);assert.equal(r.headers.get('location'),null);assert.equal(r.headers.get('set-cookie'),null);
  }
});
