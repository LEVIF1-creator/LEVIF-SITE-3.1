import test from 'node:test';
import assert from 'node:assert/strict';
import {createHmac,createHash,randomBytes} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {registerTestOrder,claimTestOrder,prepareEncryptedTestDownload} from './delivery_v10.mjs';
import {prepareEncryptedWithTestSession} from './accounts_v11.mjs';
import {encryptFileVerified} from './verified_transport_v16.mjs';

import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const source=process.env.FLUX_V16_TEST_ARCHIVE?pathToFileURL(resolve(process.env.FLUX_V16_TEST_ARCHIVE)):new URL('../../telechargements/packs/FLUX-HORIZON-STOCK-V1.zip',import.meta.url);
const zip=await readFile(source);
const hash=b=>createHash('sha256').update(b).digest('hex');
const sha256=hash(zip);
assert.equal(sha256,'f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68');
const orderSecret=randomBytes(32).toString('hex'),webhookSecret=randomBytes(32).toString('hex'),master=randomBytes(32);
const verifyPayment=async()=>true; // explicit local fake, not Stripe
const buyer='buyer@example.invalid',id='cs_test_Example1',sku='FLUX-HORIZON-STOCK-V1',version='v1';
const link_id='plink_Test1',price_id='price_Test1',payment_intent='pi_Test1',amount=2900,currency='eur';
const now=12345678, session=randomBytes(32).toString('base64url');
function event(livemode=false){
 const raw=Buffer.from(JSON.stringify({livemode,type:'checkout.session.completed',data:{object:{object:'checkout.session',id}}}));
 const signature='t='+now+',v1='+createHmac('sha256',webhookSecret).update(Buffer.concat([Buffer.from(now+'.'),raw])).digest('hex');
 return {raw,signature,webhookSecret,orderSecret,now};
}
function sessionResult(fields={}){
 return {id,livemode:false,mode:'payment',status:'complete',payment_status:'paid',payment_intent,payment_link:link_id,customer_details:{email:buyer},line_items:{has_more:false,data:[{quantity:1,price:{id:price_id}}]},amount_total:amount,currency,...fields};
}
// Fake SQL adapter. The logic under test is the actual repository JS, not PostgreSQL.
function mockDb(){
 const state={order:null,receipt:null,revoked:false,loggedIn:true,offer:{link_id,sku,version,price_id,amount,currency,sha256}};
 const db={state,async query(query,args=[]){
  if(['BEGIN','COMMIT','ROLLBACK'].includes(query))return {rows:[]};
  if(query.includes('FROM flux_market.offers'))return {rows:state.offer&&args[0]===link_id?[state.offer]:[]};
  if(query.startsWith('INSERT INTO flux_market.orders')){if(state.order)return {rowCount:0,rows:[]};state.order={session_id:args[0],link_id:args[1],email:args[2],token_hash:args[3]};return {rowCount:1,rows:[state.order]};}
  if(query.startsWith('INSERT INTO flux_market.test_order_receipts')){state.receipt={session_id:args[0],payment_intent:args[1],link_id:args[2],sku:args[3],version:args[4],amount:args[5],currency:args[6],sha256:args[7]};return {rowCount:1,rows:[]};}
  if(query.includes('FROM flux_market.test_customer_sessions'))return {rows:state.loggedIn&&args[0]===hash(session)?[{email:buyer}]:[]};
  if(query.includes('FROM flux_market.orders'))return {rows:state.order&&state.receipt&&!state.revoked?[{...state.order,...state.receipt,object_key:'flux-titan/objects/'+sha256+'.zip',revoked:false}]:[]};
  throw Error('unexpected mocked query');
 }};
 return db;
}
async function ordered(){
 const db=mockDb();const ev={...event(),retrieveSession:async()=>sessionResult()};
 assert.equal((await registerTestOrder(db,ev)).status,'registered_test');
 assert.equal((await registerTestOrder(db,ev)).status,'already_registered_test');
 const token=await claimTestOrder(db,{id,authenticatedEmail:buyer,orderSecret});
 return {db,token};
}
async function exactEncrypted(fn){const {fileURLToPath}=await import('node:url');const enc=await encryptFileVerified({source:fileURLToPath(source),master,sku,version,sha256});
 try{const resolveEncrypted=async x=>({...x,path:enc.path,bytes:zip.length});await fn(resolveEncrypted)}finally{await enc.dispose()}}
test('real historical Horizon ZIP via test order and test session',()=>exactEncrypted(async resolveEncrypted=>{
 const {db,token}=await ordered();const v=await prepareEncryptedWithTestSession(db,{session,id,orderSecret,token,resolveEncrypted,master,verifyPayment,now});
 try{assert.deepEqual(await readFile(v.path),zip);assert.equal(v.filename,sku+'.zip')}finally{await v.dispose()}
}));
test('not paid, wrong price, live webhook rejected',async()=>{
 for(const bad of [{payment_status:'unpaid'},{amount_total:1},{livemode:true}]){
  await assert.rejects(registerTestOrder(mockDb(),{...event(),retrieveSession:async()=>sessionResult(bad)}))}
 await assert.rejects(registerTestOrder(mockDb(),{...event(true),retrieveSession:async()=>sessionResult()}))
});
test('no account, wrong buyer/token, revoked; adapter never called',async()=>{
 const {db,token}=await ordered();let calls=0;const resolveEncrypted=async()=>{calls++;throw Error('must not fetch')};
 await assert.rejects(prepareEncryptedWithTestSession(db,{session:'invalid',id,orderSecret,token,resolveEncrypted,master,verifyPayment,now}));
 await assert.rejects(prepareEncryptedTestDownload(db,{id,authenticatedEmail:'other@example.invalid',orderSecret,token,resolveEncrypted,master,verifyPayment}));
 await assert.rejects(prepareEncryptedWithTestSession(db,{session,id,orderSecret,token:'0'.repeat(64),resolveEncrypted,master,verifyPayment,now}));
 db.state.revoked=true;
 await assert.rejects(prepareEncryptedWithTestSession(db,{session,id,orderSecret,token,resolveEncrypted,master,verifyPayment,now}));assert.equal(calls,0);
});
test('entitlement revoked during ciphertext fetch is refused',()=>exactEncrypted(async resolveEncrypted=>{
 const {db,token}=await ordered();
 await assert.rejects(prepareEncryptedWithTestSession(db,{session,id,orderSecret,token,master,verifyPayment,now,resolveEncrypted:async x=>{db.state.revoked=true;return resolveEncrypted(x)}}));
}));

test('refund check must be called twice; refund after fetch blocks file',()=>exactEncrypted(async resolveEncrypted=>{
 const {db,token}=await ordered();let n=0;
 await assert.rejects(prepareEncryptedWithTestSession(db,{session,id,orderSecret,token,resolveEncrypted,master,now,verifyPayment:async()=>++n===1}));assert.equal(n,2);
}));
