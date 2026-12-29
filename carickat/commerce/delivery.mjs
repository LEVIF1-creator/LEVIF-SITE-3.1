import {createHash} from 'node:crypto';
import {assertPaidOrder, CONSTITUTION_LIVE_OFFER} from './constitution-policy.mjs';

// Internal adapter, not a public endpoint. No credentials or storage URL in source.
export function createDelivery({offer,livemode,readSession,readIntent,readPrivateMaster,masterSha256,enabled=false}){
 if(typeof livemode!=='boolean'||!offer||offer.livemode!==livemode||
    !/^[a-f0-9]{64}$/.test(masterSha256)||[readSession,readIntent,readPrivateMaster].some(x=>typeof x!=='function')) throw Error('Configuration invalid');
 if(livemode&&JSON.stringify(offer)!==JSON.stringify(CONSTITUTION_LIVE_OFFER))throw Error('Live offer mismatch');
 const fixedOffer=Object.freeze({...offer});
 return async function deliver(sessionId){
  if(enabled!==true)throw Error('Delivery disabled');
  if(typeof sessionId!=='string'||sessionId.length>205||!new RegExp('^cs_'+(livemode?'live':'test')+'_[A-Za-z0-9_]+$').test(sessionId))throw Error('Invalid session');
  const session=await readSession(sessionId);
  const pi=typeof session?.payment_intent==='string'?session.payment_intent:session?.payment_intent?.id;
  if(typeof pi!=='string'||!/^pi_[A-Za-z0-9_]+$/.test(pi)||pi.length>205)throw Error('Invalid payment');
  const paymentIntent=await readIntent(pi);
  assertPaidOrder({session,paymentIntent,offer:fixedOffer,sessionId,livemode});
  const bytes=await readPrivateMaster('constitution-poster-digital');
  if(!Buffer.isBuffer(bytes)||bytes.length<8||bytes.length>4_000_000||
     bytes.subarray(0,8).toString('hex')!=='89504e470d0a1a0a'||
     createHash('sha256').update(bytes).digest('hex')!==masterSha256)throw Error('Master integrity failure');
  return {bytes,headers:{'Content-Type':'image/png','Content-Disposition':'attachment; filename="Constitution-Carickat.png"','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'}};
 };
}
