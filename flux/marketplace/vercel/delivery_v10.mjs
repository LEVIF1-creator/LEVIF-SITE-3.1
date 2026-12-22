// Internal test-mode core. No HTTP endpoint, live Stripe client or cloud activation.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto';
import {decryptFileVerified,MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
const digest=b=>createHash('sha256').update(b).digest('hex');
const hmac=(key,b)=>createHmac('sha256',key).update(b).digest('hex');
const equal=(a,b)=>typeof a==='string'&&typeof b==='string'&&/^[a-f0-9]{64}$/.test(a)&&/^[a-f0-9]{64}$/.test(b)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'));
const fail=()=>{throw Error('delivery refused');};
const email=x=>typeof x==='string'&&x.length<=254&&/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(x.trim())?x.trim().toLowerCase():fail();
const sid=x=>typeof x==='string'&&/^cs_test_[A-Za-z0-9]{1,200}$/.test(x)?x:fail();
const secret=x=>typeof x==='string'&&x.length>=32?x:fail();
const tokenFor=(key,id)=>hmac(secret(key),'flux-test-order:'+sid(id));
const MAX=4_000_000;
export function verifyTestEvent(raw,header,key,now=Math.floor(Date.now()/1000)){
  if(!Buffer.isBuffer(raw)||raw.length>1_000_000||typeof header!=='string'||header.length>4096)fail();
  secret(key);
  const fields=header.split(',').map(x=>x.trim().split('='));
  const ts=fields.filter(x=>x[0]==='t'), signatures=fields.filter(x=>x[0]==='v1');
  if(ts.length!==1||!/^\d{1,12}$/.test(ts[0][1]||'')||Math.abs(now-Number(ts[0][1]))>300)fail();
  const expected=hmac(key,Buffer.concat([Buffer.from(ts[0][1]+'.'),raw]));
  if(!signatures.some(x=>equal(x[1],expected)))fail();
  const e=JSON.parse(raw.toString('utf8'));
  if(e.livemode!==false||!['checkout.session.completed','checkout.session.async_payment_succeeded'].includes(e.type)||e.data?.object?.object!=='checkout.session')fail();
  return sid(e.data.object.id);
}
export async function registerTestOrder(db,{raw,signature,webhookSecret,orderSecret,retrieveSession,now=Math.floor(Date.now()/1000)}){
  const id=verifyTestEvent(raw,signature,webhookSecret,now);
  secret(orderSecret);
  // Adapter must retrieve the canonical session with expanded line_items, never trust browser input.
  const s=await retrieveSession(id);
  if(s?.id!==id||s.livemode!==false||s.mode!=='payment'||s.status!=='complete'||s.payment_status!=='paid'||!/^pi_[A-Za-z0-9]+$/.test(s.payment_intent||'')||!/^plink_[A-Za-z0-9]+$/.test(s.payment_link||''))fail();
  const buyer=email(s.customer_details?.email);
  const items=s.line_items?.data;
  if(s.line_items?.has_more!==false||!Array.isArray(items)||items.length!==1||items[0].quantity!==1)fail();
  await db.query('BEGIN');
  try{
    const {rows:[o]}=await db.query('SELECT o.link_id,o.sku,o.version,o.price_id,o.amount,o.currency,r.sha256 FROM flux_market.offers o JOIN flux_market.releases r USING(sku,version) JOIN flux_market.products p USING(sku) WHERE o.link_id=$1 AND o.enabled AND r.verified AND p.published AND p.price_cents=o.amount AND p.currency=o.currency FOR SHARE OF o,r,p',[s.payment_link]);
    if(!o||items[0].price?.id!==o.price_id||s.amount_total!==o.amount||s.currency!==o.currency)fail();
    const hash=digest(tokenFor(orderSecret,id));
    const inserted=await db.query('INSERT INTO flux_market.orders(session_id,link_id,email,token_hash,created) VALUES($1,$2,$3,$4,$5) ON CONFLICT(session_id) DO NOTHING RETURNING session_id',[id,o.link_id,buyer,hash,now]);
    if(inserted.rowCount===1){
      await db.query('INSERT INTO flux_market.test_order_receipts(session_id,payment_intent,link_id,sku,version,amount,currency,sha256) VALUES($1,$2,$3,$4,$5,$6,$7,$8)',[id,s.payment_intent,o.link_id,o.sku,o.version,o.amount,o.currency,o.sha256]);
    }else{
      const {rows:[old]}=await db.query('SELECT a.email,a.token_hash,a.revoked,t.* FROM flux_market.orders a JOIN flux_market.test_order_receipts t USING(session_id) WHERE a.session_id=$1 FOR SHARE OF a,t',[id]);
      if(!old||old.revoked||old.email!==buyer||!equal(old.token_hash,hash)||old.payment_intent!==s.payment_intent||['link_id','sku','version','amount','currency','sha256'].some(k=>old[k]!==o[k]))fail();
    }
    await db.query('COMMIT');
    return {status:inserted.rowCount===1?'registered_test':'already_registered_test'};
  }catch(e){await db.query('ROLLBACK');throw e;}
}
async function entitlement(db,id,authenticatedEmail,orderSecret){
  const buyer=email(authenticatedEmail),token=tokenFor(orderSecret,id);
  const {rows:[r]}=await db.query('SELECT a.email,a.token_hash,t.sku,t.version,t.sha256,t.payment_intent,t.amount,t.currency,r.object_key FROM flux_market.orders a JOIN flux_market.test_order_receipts t USING(session_id) JOIN flux_market.releases r ON r.sku=t.sku AND r.version=t.version WHERE a.session_id=$1 AND NOT a.revoked AND r.verified AND r.sha256=t.sha256 AND a.link_id=t.link_id',[id]);
  if(!r||r.email!==buyer||!equal(r.token_hash,digest(token))||r.object_key!=='flux-titan/objects/'+r.sha256+'.zip')fail();
  return {r,token};
}
// Internal V22 read-only view over the same V10 entitlement gate.
export async function inspectTestOrderEntitlement(db,{id,authenticatedEmail,orderSecret}){
  const {r}=await entitlement(db,id,authenticatedEmail,orderSecret);
  if(typeof r.sku!=='string'||!/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(r.sku)||
     typeof r.version!=='string'||!/^[A-Za-z0-9_.-]{1,64}$/.test(r.version)||typeof r.sha256!=='string'||!/^[a-f0-9]{64}$/.test(r.sha256)||
     !/^pi_[A-Za-z0-9]+$/.test(r.payment_intent||'')||!Number.isSafeInteger(r.amount)||r.amount<=0||
     !/^[a-z]{3}$/.test(r.currency||''))fail();
  // Never return the buyer, order token or archive location.
  return Object.freeze({sku:r.sku,version:r.version,sha256:r.sha256,payment_intent:r.payment_intent,amount:r.amount,currency:r.currency});
}
// authenticatedEmail must come from a verified server-side account session, not request data.
export async function claimTestOrder(db,{id,authenticatedEmail,orderSecret}){
  return (await entitlement(db,id,authenticatedEmail,orderSecret)).token;
}
export async function downloadTestOrder(db,{id,authenticatedEmail,orderSecret,token,readPrivate}){
  const {r,token:expected}=await entitlement(db,id,authenticatedEmail,orderSecret);
  if(!equal(token,expected))fail();
  // Adapter must return a private stream; never expose storage URLs. Bounded buffer for Vercel.
  const stream=await readPrivate(r.object_key);
  const chunks=[];let n=0;
  for await(const chunk of stream){if(!(chunk instanceof Uint8Array))fail();n+=chunk.byteLength;if(n>MAX)fail();chunks.push(Buffer.from(chunk));}
  const bytes=Buffer.concat(chunks,n);
  if(!n||digest(bytes)!==r.sha256)fail();
  // Recheck revocation after I/O before returning bytes.
  const check=await entitlement(db,id,authenticatedEmail,orderSecret);
  if(check.r.sha256!==r.sha256||check.r.object_key!==r.object_key)fail();
  return {filename:r.sku+'.zip',bytes};
}


// Test-only seam: the trusted server adapter resolves the exact ciphertext from
// its approved registry. Never pass user-controlled URL/path/key to this call.
// The caller supplies the Stripe-derived authenticated account identity, then
// streams the pre-verified file and disposes it on completion or cancellation.
export async function prepareEncryptedTestDownload(db,{id,authenticatedEmail,orderSecret,token,resolveEncrypted,master,verifyPayment}){
  const first=await entitlement(db,id,authenticatedEmail,orderSecret);
  const {r,token:expected}=first;
  if(!equal(token,expected)||typeof resolveEncrypted!=='function'||typeof verifyPayment!=='function')fail();
  const payment=Object.freeze({payment_intent:r.payment_intent,amount:r.amount,currency:r.currency});
  if(await verifyPayment(payment)!==true)fail();
  let encrypted,verified;
  try{
    encrypted=await resolveEncrypted(Object.freeze({sku:r.sku,version:r.version,sha256:r.sha256}));
    if(!encrypted||encrypted.sku!==r.sku||encrypted.version!==r.version||encrypted.sha256!==r.sha256||
       typeof encrypted.path!=='string'||!Number.isSafeInteger(encrypted.bytes)||
       encrypted.bytes<4||encrypted.bytes>MAX_ARCHIVE_BYTES)fail();
    verified=await decryptFileVerified({source:encrypted.path,master,sku:r.sku,version:r.version,sha256:r.sha256,bytes:encrypted.bytes});
    const check=await entitlement(db,id,authenticatedEmail,orderSecret);
    if(check.r.sha256!==r.sha256||check.r.sku!==r.sku||check.r.version!==r.version||check.r.object_key!==r.object_key||check.r.payment_intent!==payment.payment_intent||check.r.amount!==payment.amount||check.r.currency!==payment.currency)fail();
    if(await verifyPayment(payment)!==true)fail();
    return {...verified,filename:r.sku+'.zip'};
  }catch(e){await verified?.dispose();throw e;}
  finally{try{await encrypted?.dispose?.()}catch(e){await verified?.dispose();throw e}}
}
