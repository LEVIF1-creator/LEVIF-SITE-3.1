import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,createHmac,randomBytes} from 'node:crypto';
import {readFile,readdir,mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {createServer,request} from 'node:http';
import {once} from 'node:events';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve,join} from 'node:path';
import {createLocalTestDownloadHandler} from './local_download_http_v17.mjs';
import {createStripeTestReader} from './stripe_test_reader_v16.mjs';
import {registerTestOrder} from './delivery_v10.mjs';
import {encryptFileVerified} from './verified_transport_v16.mjs';
// Each node:test file executes in its own process. Isolate temporary-file
// evidence from other concurrently running test suites.
const testTmp=await mkdtemp(join(tmpdir(),'flux-http-test-'));
const priorTmp=Object.fromEntries(['TMPDIR','TMP','TEMP'].map(k=>[k,process.env[k]]));
for(const k of Object.keys(priorTmp))process.env[k]=testTmp;
test.after(async()=>{
 try{assert.deepEqual(await readdir(testTmp),[])}
 finally{for(const [k,v] of Object.entries(priorTmp))v===undefined?delete process.env[k]:process.env[k]=v; await rm(testTmp,{recursive:true,force:true})}
});
const source=process.env.FLUX_V16_TEST_ARCHIVE?pathToFileURL(resolve(process.env.FLUX_V16_TEST_ARCHIVE)):new URL('../../telechargements/packs/FLUX-HORIZON-STOCK-V1.zip',import.meta.url);
const zip=await readFile(source);
const hash=b=>createHash('sha256').update(b).digest('hex');
const sha256=hash(zip);assert.equal(sha256,'f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68');
const orderSecret=randomBytes(32).toString('hex'),webhookSecret=randomBytes(32).toString('hex'),master=randomBytes(32);
const buyer='buyer@example.invalid',id='cs_test_Example1',sku='FLUX-HORIZON-STOCK-V1',version='v1';
const link_id='plink_Test1',price_id='price_Test1',payment_intent='pi_Test1',amount=2900,currency='eur';
const session=randomBytes(32).toString('base64url'),policyVersion='local-test-v1';
async function fixture(fn){
 const tempBefore=(await readdir(tmpdir())).filter(x=>x.startsWith('flux-verified-')).sort();
 let time=12345678,expires=time+10,consentExpires=time+20,revoked=false,consentRevoked=false,refundAt=999,counts=0,reads=0,archive,handler;
 const state={order:null,receipt:null,offer:{link_id,sku,version,price_id,amount,currency,sha256}};
 const db={async query(query,args=[]){
  if(['BEGIN','COMMIT','ROLLBACK'].includes(query))return {rows:[]};
  if(query.includes('FROM flux_market.offers'))return {rows:args[0]===link_id?[state.offer]:[]};
  if(query.startsWith('INSERT INTO flux_market.orders')){state.order={session_id:args[0],link_id:args[1],email:args[2],token_hash:args[3]};return {rowCount:1,rows:[state.order]};}
  if(query.startsWith('INSERT INTO flux_market.test_order_receipts')){state.receipt={session_id:args[0],payment_intent:args[1],link_id:args[2],sku:args[3],version:args[4],amount:args[5],currency:args[6],sha256:args[7]};return {rowCount:1,rows:[]};}
  if(query.includes('FROM flux_market.test_customer_sessions'))return {rows:args[1]<expires&&args[0]===hash(session)?[{email:buyer}]:[]};
  if(query.includes('FROM flux_market.orders'))return {rows:state.order&&state.receipt&&!revoked?[{...state.order,...state.receipt,object_key:'flux-titan/objects/'+sha256+'.zip',revoked:false}]:[]};
  throw Error('unexpected mocked query');
 }};
 const s={object:'checkout.session',id,livemode:false,mode:'payment',status:'complete',payment_status:'paid',payment_intent,payment_link:link_id,customer_details:{email:buyer},line_items:{has_more:false,data:[{quantity:1,price:{id:price_id}}]},amount_total:amount,currency};
 const stripeReader=createStripeTestReader({apiKey:'sk_test_FakeKey1234567890',fetchImpl:async(url,init)=>{
  assert.equal(init.method,'GET');assert.ok(url.startsWith('https://api.stripe.com/v1/'));
  if(url.includes('checkout/sessions/'))return new Response(JSON.stringify(s));
  counts++;let refund=counts>=refundAt;
  return new Response(JSON.stringify({object:'payment_intent',id:payment_intent,livemode:false,status:'succeeded',amount,amount_received:amount,currency,latest_charge:{object:'charge',id:'ch_Test1',payment_intent,livemode:false,status:'succeeded',paid:true,captured:true,amount,amount_captured:amount,currency,refunded:refund,disputed:false,amount_refunded:refund?1:0}}));
 }});
 const raw=Buffer.from(JSON.stringify({livemode:false,type:'checkout.session.completed',data:{object:{object:'checkout.session',id}}}));
 const signature='t='+time+',v1='+createHmac('sha256',webhookSecret).update(Buffer.concat([Buffer.from(time+'.'),raw])).digest('hex');
 assert.equal((await registerTestOrder(db,{raw,signature,webhookSecret,orderSecret,now:time,retrieveSession:stripeReader.retrievePaidSession})).status,'registered_test');
 counts=0;archive=await encryptFileVerified({source:fileURLToPath(source),master,sku,version,sha256});
 const logs=[];let hook=async()=>{};
 const server=createServer((req,res)=>handler(req,res));server.listen(0,'127.0.0.1');await once(server,'listening');
 const origin='http://127.0.0.1:'+server.address().port;
 handler=createLocalTestDownloadHandler({mode:'test',origin,db,orderSecret,master,stripeReader,now:()=>time,policyVersion,trace:x=>logs.push(x),
  readConsent:async()=>({orderId:id,email:buyer,policyVersion,acceptedAt:12345677,expiresAt:consentExpires,revoked:consentRevoked}),
  resolveEncrypted:async q=>{reads++;await hook();return {...q,path:archive.path,bytes:zip.length}}
 });
 const call=(over={})=>fetch(origin+'/internal/flux/test/download'+(over.suffix||''),{method:over.method||'POST',headers:{Origin:origin,Cookie:'flux_test_session='+session,'Content-Type':'application/json',...over.headers},body:over.body||JSON.stringify({id})});
 try{await fn({call,logs,origin,server,counts:()=>counts,reads:()=>reads,hook:f=>hook=f,tick:(n=11)=>time+=n,revoke:()=>revoked=true,refund:n=>refundAt=n,revokeConsent:()=>consentRevoked=true,expireConsent:()=>consentExpires=time+1})}
 finally{await new Promise(r=>server.close(r));await archive.dispose();
  // In an isolated TMPDIR, neither successful nor aborted/denied requests leak plaintext.
  for(let i=0;i<100;i++){const after=(await readdir(tmpdir())).filter(x=>x.startsWith('flux-verified-')).sort();if(JSON.stringify(after)===JSON.stringify(tempBefore))break;await new Promise(r=>setTimeout(r,10))}
  assert.deepEqual((await readdir(tmpdir())).filter(x=>x.startsWith('flux-verified-')).sort(),tempBefore);
 }
}
test('real historical ZIP via actual V11 and V10, Stripe reader fake HTTP',()=>fixture(async a=>{
 const r=await a.call();assert.equal(r.status,200);assert.equal(hash(Buffer.from(await r.arrayBuffer())),sha256);
 assert.equal(r.headers.get('cache-control'),'private, no-store, max-age=0');assert.equal(a.counts(),2);assert.equal(a.reads(),1);
 assert.ok(r.headers.get('content-disposition').includes(sku));for(let i=0;i<100&&!a.logs.length;i++)await new Promise(r=>setTimeout(r,10));assert.deepEqual(a.logs,[{event:'test_download_completed'}]);
}));
test('no URL secret, no unauthenticated access, no origin forgery',()=>fixture(async a=>{
 for(const x of [{suffix:'?id='+id},{headers:{Cookie:'bad'}},{headers:{Origin:'https://example.invalid'}},{body:JSON.stringify({id,token:'secret'})},{body:'x'.repeat(1025)}]){
  let r;try{r=await a.call(x)}catch{continue}assert.ok(r.status>=400);assert.equal((await r.arrayBuffer()).byteLength,0);
 }assert.equal(a.reads(),0);assert.equal(a.counts(),0);
}));
test('no durable consent or revoked before IO',()=>fixture(async a=>{a.revokeConsent();assert.equal((await a.call()).status,403);assert.equal(a.reads(),0)}));
test('session expires while ciphertext is read',()=>fixture(async a=>{a.hook(async()=>a.tick());const r=await a.call();assert.equal(r.status,403);assert.equal((await r.arrayBuffer()).byteLength,0)}));
test('consent expires while ciphertext is read',()=>fixture(async a=>{a.expireConsent();a.hook(async()=>a.tick(2));const r=await a.call();assert.equal(r.status,403);assert.equal((await r.arrayBuffer()).byteLength,0)}));
test('refund after IO blocks plaintext',()=>fixture(async a=>{a.refund(2);const r=await a.call();assert.equal(r.status,403);assert.equal(await r.text(),'');assert.equal(a.counts(),2)}));
test('revocation after IO blocks plaintext',()=>fixture(async a=>{a.hook(async()=>a.revoke());const r=await a.call();assert.equal(r.status,403);assert.equal(await r.text(),'')}));
test('disconnected client is refused after IO and cleanup eventually runs',()=>fixture(async a=>{
 let finish,entered;const blocked=new Promise(r=>finish=r),started=new Promise(r=>entered=r);
 a.hook(async()=>{entered();await blocked});
 const u=new URL(a.origin+'/internal/flux/test/download');
 const req=request(u,{method:'POST',headers:{Origin:a.origin,Cookie:'flux_test_session='+session,'Content-Type':'application/json'}});
 req.on('error',()=>{});req.end(JSON.stringify({id}));await started;const closed=new Promise(r=>req.once('close',r));req.destroy();await closed;await new Promise(r=>setTimeout(r,20));finish();
 for(let i=0;i<100&&!a.logs.length;i++)await new Promise(r=>setTimeout(r,10));
 assert.deepEqual(a.logs,[{event:'test_download_interrupted'}]);
}));

test('handler factory refuses production and missing consent adapter',()=>{
 const opts={mode:'test',origin:'http://127.0.0.1:12345',db:{query(){}},orderSecret,master,resolveEncrypted(){},stripeReader:{assertPaymentCurrent(){}},readConsent(){},policyVersion};
 assert.throws(()=>createLocalTestDownloadHandler({...opts,mode:'live'}));
 assert.throws(()=>createLocalTestDownloadHandler({...opts,readConsent:undefined}));
 const old=process.env.NODE_ENV;process.env.NODE_ENV='production';
 try{assert.throws(()=>createLocalTestDownloadHandler(opts))}
 finally{if(old===undefined)delete process.env.NODE_ENV;else process.env.NODE_ENV=old}
});

