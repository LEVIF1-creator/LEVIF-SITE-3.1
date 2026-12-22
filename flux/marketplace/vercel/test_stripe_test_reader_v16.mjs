import test from 'node:test';
import assert from 'node:assert/strict';
import {createStripeTestReader} from './stripe_test_reader_v16.mjs';
const id='cs_test_Example1',pi='pi_Test1',amt=2900;
const key='rk_test_FAKEFORUNITTESTONLY';
const baseSession={id,object:'checkout.session',status:'complete',payment_status:'paid',livemode:false,mode:'payment',payment_link:'plink_Test1',payment_intent:pi,amount_total:amt,currency:'eur',line_items:{has_more:false,data:[{quantity:1,price:{id:'price_Test1'}}]}};
const charge={id:'ch_Test1',object:'charge',payment_intent:pi,livemode:false,status:'succeeded',paid:true,captured:true,amount:amt,amount_captured:amt,currency:'eur',refunded:false,disputed:false,amount_refunded:0};
const intent={id:pi,object:'payment_intent',livemode:false,status:'succeeded',amount:amt,amount_received:amt,currency:'eur',latest_charge:charge};
function mock(opts={}){
 const calls=[];
 const apiKey=opts.apiKey??key;
 const fetchImpl=async(url,input)=>{calls.push({url,method:input.method,redirect:input.redirect,auth:input.headers.Authorization=== 'Bearer '+apiKey});
 if(opts.status)return new Response('fail',{status:opts.status});
 if(url.includes('checkout/sessions/'))return Response.json({...baseSession,...opts.session});
 if(url.includes('payment_intents/'))return Response.json({...intent,...opts.intent,latest_charge:{...charge,...opts.charge}});
 throw Error('unexpected path')};
 return {reader:createStripeTestReader({apiKey,fetchImpl}),calls};
}
test('canonical test session and actual charge fetched read only',async()=>{
 const {reader,calls}=mock();assert.equal((await reader.retrievePaidSession(id)).id,id);assert.equal(calls.length,2);
 assert.ok(calls.every(c=>c.url.startsWith('https://api.stripe.com/v1/')&&c.method==='GET'&&c.redirect==='error'&&c.auth));
});
test('anonymous claimable sandbox key accepted without changing read-only verification',async()=>{
 for(const prefix of ['sk_test_','rk_test_','rkcs_test_']){
  const {reader,calls}=mock({apiKey:prefix+'FAKEFORUNITTESTONLY'});
  assert.equal((await reader.retrievePaidSession(id)).id,id);
  assert.equal(calls.length,2);
  assert.ok(calls.every(c=>c.url.startsWith('https://api.stripe.com/v1/')&&c.method==='GET'&&c.redirect==='error'&&c.auth));
 }
});
test('refuse live or invalid key/ID before I/O',async()=>{
 let io=0;
 const fetchImpl=async()=>{io++;throw Error('must not fetch')};
 for(const apiKey of ['sk_live_123456789012','rk_live_123456789012','rkcs_live_123456789012','pk_test_123456789012','rkcs_test_short','rkcs_test_123456789012!']){
  assert.throws(()=>createStripeTestReader({apiKey,fetchImpl}),/Stripe sandbox verification refused/);
 }
 assert.equal(io,0);
 const {reader,calls}=mock();await assert.rejects(reader.retrievePaidSession('cs_live_bad'));assert.equal(calls.length,0);
});
test('unpaid, live, incomplete session or paginated line items refuses',async()=>{
 for(const session of [{payment_status:'unpaid'},{livemode:true},{status:'open'},{line_items:{has_more:true,data:[]}}]){
 const {reader,calls}=mock({session});await assert.rejects(reader.retrievePaidSession(id));assert.equal(calls.length,1)}
});
test('full/partial refund, dispute, wrong intent, captured false refuse',async()=>{
 for(const charge of [{refunded:true,amount_refunded:amt},{amount_refunded:1},{disputed:true},{payment_intent:'pi_Other'},{captured:false},{livemode:true}]){
 const {reader}=mock({charge});await assert.rejects(reader.retrievePaidSession(id))}
});
test('payment intent amount and identity, status, failure and 429 fail closed',async()=>{
 for(const intent of [{id:'pi_Other'},{amount_received:2},{status:'processing'},{currency:'usd'},{livemode:true}]){
 await assert.rejects(mock({intent}).reader.assertPaymentCurrent({payment_intent:pi,amount:amt,currency:'eur'}))}
 const {reader,calls}=mock({status:429});await assert.rejects(reader.retrievePaidSession(id));assert.equal(calls.length,1)
});
