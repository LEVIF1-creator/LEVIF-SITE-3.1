// Stripe API test/sandbox READ ONLY. Never accept or log a live key.
// API contract: Checkout Session retrieve with expanded line_items;
// PaymentIntent retrieve with expanded latest_charge. Pin a documented version;
// callers may select the verified sandbox account version. Anonymous sandbox verified; LEVIF sandbox configuration pending.
const refuse=()=>{throw Error('Stripe sandbox verification refused')};
const goodId=(s,p)=>typeof s==='string'&&s.length<=205&&new RegExp('^'+p+'[A-Za-z0-9]+$').test(s);
export function createStripeTestReader({apiKey,fetchImpl=fetch,apiVersion='2025-03-31.basil',timeoutMs=10_000}){
 if(typeof apiKey!=='string'||!/^(sk|rk|rkcs)_test_[A-Za-z0-9]{12,}$/.test(apiKey)||
 typeof fetchImpl!=='function'||!/^\d{4}-\d{2}-\d{2}\.[a-z]+$/.test(apiVersion)||
 !Number.isSafeInteger(timeoutMs)||timeoutMs<100||timeoutMs>60_000)refuse();
 async function get(path){
  let r;try{r=await fetchImpl('https://api.stripe.com/v1/'+path,{method:'GET',headers:{Authorization:'Bearer '+apiKey,'Stripe-Version':apiVersion},redirect:'error',signal:AbortSignal.timeout(timeoutMs)})}catch{refuse()}
  if(r?.status!==200||!r.body)refuse();
  const chunks=[];let n=0;try{for await(const p of r.body){n+=p.length;if(n>1_000_000)refuse();chunks.push(Buffer.from(p))}
   return JSON.parse(Buffer.concat(chunks).toString('utf8'))}catch{refuse()}
 }
 async function assertPaymentCurrent({payment_intent,amount,currency}){
  if(!goodId(payment_intent,'pi_')||!Number.isSafeInteger(amount)||amount<=0||typeof currency!=='string'||!(/^[a-z]{3}$/).test(currency))refuse();
  const p=await get('payment_intents/'+payment_intent+'?expand%5B%5D=latest_charge');
  const c=p?.latest_charge;
  if(p?.object!=='payment_intent'||p.id!==payment_intent||p.livemode!==false||p.status!=='succeeded'||p.amount!==amount||p.amount_received!==amount||p.currency!==currency||
     c?.object!=='charge'||!goodId(c.id,'ch_')||c.payment_intent!==payment_intent||c.livemode!==false||c.status!=='succeeded'||c.paid!==true||c.captured!==true||c.amount!==amount||c.amount_captured!==amount||c.currency!==currency||
     c.refunded!==false||c.disputed!==false||c.amount_refunded!==0)refuse();
  return true;
 }
 async function retrievePaidSession(id){
  if(!goodId(id,'cs_test_'))refuse();
  const s=await get('checkout/sessions/'+id+'?expand%5B%5D=line_items');
  if(s?.object!=='checkout.session'||s.id!==id||s.livemode!==false||s.status!=='complete'||s.payment_status!=='paid'||s.mode!=='payment'||
      !goodId(s.payment_link,'plink_')||s.line_items?.has_more!==false||!Array.isArray(s.line_items.data)||s.line_items.data.length!==1)refuse();
  await assertPaymentCurrent({payment_intent:s.payment_intent,amount:s.amount_total,currency:s.currency});
  return s; // existing V10 registerTestOrder verifies offer, currency, amount, quantity, price, buyer
 }
 return {retrievePaidSession,assertPaymentCurrent};
}
