// CariCkat commerce policy v0.1. Pure validation only; no HTTP route, no network or publication.
export const CONSTITUTION_LIVE_OFFER=Object.freeze({
  "sku": "constitution-poster-digital",
  "livemode": true,
  "link": "plink_1TZ7f8BhFbcQiD01ObhFuzp5",
  "price": "price_1TZ7f1BhFbcQiD015FkmqHt3",
  "product": "prod_UYE7JcT5GFROsM",
  "amount": 1299,
  "currency": "eur"
});
export function assertPaidOrder({session,paymentIntent,offer,sessionId,livemode}) {
  const fail=()=>{throw new Error("Paiement non admissible");};
  const validId=(x,p)=>typeof x==="string"&&x.length<=205&&x.startsWith(p)&&/^[A-Za-z0-9_]+$/.test(x);
  const objectId=x=>typeof x==="string"?x:x?.id;
  if(typeof livemode!=="boolean"||!offer||offer.livemode!==livemode||
    !validId(offer.link,"plink_")||!validId(offer.price,"price_")||!validId(offer.product,"prod_")||
    offer.amount!==1299||offer.currency!=="eur"||offer.sku!=="constitution-poster-digital")fail();
  if(!validId(sessionId,livemode?"cs_live_":"cs_test_")||
    session?.object!=="checkout.session"||session.id!==sessionId||session.livemode!==livemode||
    session.status!=="complete"||session.payment_status!=="paid"||session.mode!=="payment"||
    objectId(session.payment_link)!==offer.link||session.amount_total!==offer.amount||session.currency!==offer.currency)fail();
  const lineItems=session.line_items;
  const item=lineItems?.data?.[0];
  if(lineItems?.has_more!==false||!Array.isArray(lineItems.data)||lineItems.data.length!==1||
    item?.quantity!==1||item.amount_total!==offer.amount||item.currency!==offer.currency||
    item.price?.id!==offer.price||objectId(item.price.product)!==offer.product||
    item.price.unit_amount!==offer.amount||item.price.currency!==offer.currency)fail();
  const p=paymentIntent,c=p?.latest_charge;
  if(!validId(objectId(session.payment_intent),"pi_")||p?.object!=="payment_intent"||
    p.id!==objectId(session.payment_intent)||p.livemode!==livemode||p.status!=="succeeded"||
    p.amount!==offer.amount||p.amount_received!==offer.amount||p.currency!==offer.currency||
    c?.object!=="charge"||!validId(c.id,"ch_")||objectId(c.payment_intent)!==p.id||
    c.livemode!==livemode||c.status!=="succeeded"||c.paid!==true||c.captured!==true||
    c.amount!==offer.amount||c.amount_captured!==offer.amount||c.currency!==offer.currency||
    c.refunded!==false||c.disputed!==false||c.amount_refunded!==0)fail();
  return Object.freeze({sku:offer.sku,sessionId,paymentIntentId:p.id,chargeId:c.id,amount:offer.amount,currency:offer.currency,livemode});
}

// Synthetic test fixtures: these identifiers are not Stripe resources.
function fixture(){
 const offer={sku:"constitution-poster-digital",livemode:false,link:"plink_fixture",price:"price_fixture",product:"prod_fixture",amount:1299,currency:"eur"};
 const sessionId="cs_test_fixture123";
 const session={object:"checkout.session",id:sessionId,livemode:false,status:"complete",payment_status:"paid",mode:"payment",payment_link:offer.link,amount_total:1299,currency:"eur",payment_intent:"pi_fixture",line_items:{has_more:false,data:[{quantity:1,amount_total:1299,currency:"eur",price:{id:offer.price,product:offer.product,unit_amount:1299,currency:"eur"}}]}};
 const paymentIntent={object:"payment_intent",id:"pi_fixture",livemode:false,status:"succeeded",amount:1299,amount_received:1299,currency:"eur",latest_charge:{object:"charge",id:"ch_fixture",payment_intent:"pi_fixture",livemode:false,status:"succeeded",paid:true,captured:true,amount:1299,amount_captured:1299,currency:"eur",refunded:false,disputed:false,amount_refunded:0}};
 return {session,paymentIntent,offer,sessionId,livemode:false};
}
function runPolicyTests(assertPaidOrder,fixture){
 const cases=[
 ["paid",null],
 ["unpaid",x=>x.session.payment_status="unpaid"],
 ["open",x=>x.session.status="open"],
 ["subscription",x=>x.session.mode="subscription"],
 ["other link",x=>x.session.payment_link="plink_other"],
 ["other price",x=>x.session.line_items.data[0].price.id="price_other"],
 ["other product",x=>x.session.line_items.data[0].price.product="prod_other"],
 ["wrong amount",x=>x.session.amount_total=1000],
 ["wrong currency",x=>x.session.currency="usd"],
 ["quantity",x=>x.session.line_items.data[0].quantity=2],
 ["extra item",x=>x.session.line_items.data.push(x.session.line_items.data[0])],
 ["pagination",x=>x.session.line_items.has_more=true],
 ["line total",x=>x.session.line_items.data[0].amount_total=0],
 ["line currency",x=>x.session.line_items.data[0].currency="usd"],
 ["line unit price",x=>x.session.line_items.data[0].price.unit_amount=1000],
 ["wrong session",x=>x.session.id="cs_test_other"],
 ["wrong mode",x=>x.session.livemode=true],
 ["live offer in test",x=>x.offer.livemode=true],
 ["different payment intent",x=>x.paymentIntent.id="pi_other"],
 ["payment not settled",x=>x.paymentIntent.status="processing"],
 ["wrong received",x=>x.paymentIntent.amount_received=1200],
 ["wrong payment currency",x=>x.paymentIntent.currency="usd"],
 ["missing charge",x=>delete x.paymentIntent.latest_charge],
 ["wrong charge parent",x=>x.paymentIntent.latest_charge.payment_intent="pi_other"],
 ["not captured",x=>x.paymentIntent.latest_charge.captured=false],
 ["refunded",x=>x.paymentIntent.latest_charge.refunded=true],
 ["partial refund",x=>x.paymentIntent.latest_charge.amount_refunded=1],
 ["disputed",x=>x.paymentIntent.latest_charge.disputed=true],
 ["wrong charged amount",x=>x.paymentIntent.latest_charge.amount=1399],
 ["wrong captured amount",x=>x.paymentIntent.latest_charge.amount_captured=1200],
 ["charge live",x=>x.paymentIntent.latest_charge.livemode=true],
 ["wrong SKU",x=>x.offer.sku="flux"],
 ["wrong configured amount",x=>x.offer.amount=1000],
 ["no offer",x=>x.offer=null],
 ["missing session",x=>x.session=null],
 ["missing intent",x=>x.paymentIntent=null],
 ["missing sessionId",x=>x.sessionId=""],
 ];
 for(const [name,mutate] of cases){
   const f=fixture(); if(mutate)mutate(f);
   let accepted=false;
   try{const r=assertPaidOrder(f);accepted=r.sku==="constitution-poster-digital"&&r.amount===1299&&r.livemode===false;}catch{}
   if(accepted!==!mutate)throw new Error("Test failed: "+name);
 }
 return cases.map(([name])=>name);
}
export function selfTest(){return runPolicyTests(assertPaidOrder,fixture);}
