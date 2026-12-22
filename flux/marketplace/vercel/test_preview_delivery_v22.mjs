import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,createHmac,randomBytes} from 'node:crypto';
import {readFile,mkdtemp,rm,readdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createPreviewCommerceHandlers} from './preview_delivery_v22.mjs';
import {createPreviewDatabase,previewOrigin} from './preview_guard_v22.mjs';
import {createTestConsentStore} from './consent_v17.mjs';
import {createTestReleaseRegistry} from './release_registry_v17.mjs';
import {createLocalTestDownloadHandler} from './local_download_http_v17.mjs';
import {encryptFileVerified} from './verified_transport_v16.mjs';
const origin='https://flux-receipt-git-test-example.vercel.app',sid='cs_test_Example1',pi='pi_Test1',buyer='buyer@example.invalid',sku='FLUX-HORIZON-STOCK-V1',version='v1',price=2900,currency='eur',session=randomBytes(32).toString('base64url'),policy='policy-test-v1';
const source=process.env.FLUX_V16_TEST_ARCHIVE?resolve(process.env.FLUX_V16_TEST_ARCHIVE):fileURLToPath(new URL('../../telechargements/packs/FLUX-HORIZON-STOCK-V1.zip',import.meta.url));
const zip=await readFile(source);const hash=x=>createHash('sha256').update(x).digest('hex'),sha256=hash(zip);
assert.equal(sha256,'f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68');
const time=12345678,master=randomBytes(32),orderSecret=randomBytes(32).toString('hex'),policySha256=hash('test policy fixture');
const cfg=()=>({VERCEL:'1',VERCEL_ENV:'preview',VERCEL_TARGET_ENV:'preview',VERCEL_URL:new URL(origin).hostname,NODE_ENV:'production',FLUX_MARKET_PREVIEW_TEST_ENABLED:'true',
 FLUX_MARKET_TEST_DATABASE_URL:'postgresql://test_reader:fixture@db.example.invalid/flux_market_test?sslmode=verify-full',FLUX_MARKET_TEST_DATABASE_NAME:'flux_market_test',
 FLUX_MARKET_TEST_STRIPE_KEY:'rkcs_test_FAKEFORUNITTESTONLY',FLUX_MARKET_TEST_ORDER_SECRET:orderSecret,FLUX_MARKET_TEST_ARCHIVE_MASTER_HEX:master.toString('hex'),
 FLUX_MARKET_TEST_POLICY_VERSION:policy,FLUX_MARKET_TEST_POLICY_SHA256:policySha256,FLUX_MARKET_TEST_RELEASE_OWNER:'test-owner',FLUX_MARKET_TEST_RELEASE_REPO:'test-repo'});
const req=(kind='download',over={})=>new Request((over.originUrl||origin)+'/api/flux-market/'+kind+(over.suffix||''),{method:over.method||'POST',
 headers:{Origin:origin,Cookie:'__Host-flux_test_session='+session,'Content-Type':'application/json','Sec-Fetch-Site':'same-origin',...over.headers},
 body:(over.method||'POST')==='POST'?(over.raw||JSON.stringify(over.body||{session_id:sid})):undefined});
async function fixture(fn){
 // This is a mock provider suite. Actual encryption/decryption and request
 // streaming are executed locally. No remote Stripe/GitHub/DB request occurs.
 const isolated=await mkdtemp(join(tmpdir(),'flux-preview-fixture-'));const prior=[process.env.TMPDIR,process.env.TEMP,process.env.TMP];
 [process.env.TMPDIR,process.env.TEMP,process.env.TMP]=[isolated,isolated,isolated];
 const archive=await encryptFileVerified({source,master,sku,version,sha256}),encrypted=await readFile(archive.path),assetName=hash(JSON.stringify([sku,version,sha256]))+'.fluxenc';
 const env=cfg(),state={buyer,revoked:false,consent:true,sessionValid:true,readOnly:true,database:'flux_market_test',ready:true,refund:false,corrupt:false,changeAfterFetch:null,db:0,stripe:0,release:0,connect:0,releaseClient:0,events:[]};
 const tokenHash=hash(createHmac('sha256',orderSecret).update('flux-test-order:'+sid).digest('hex'));
 const poolFactory=async opts=>{
  assert.equal(opts.connectionString,env.FLUX_MARKET_TEST_DATABASE_URL);assert.ok(opts.options.includes('default_transaction_read_only=on'));
  return {async connect(){state.connect++;return {release(){state.releaseClient++},async query(q,args=[]){state.db++;assert.match(q,/^\s*SELECT\b/i);
   if(q.startsWith('SELECT current_database()'))return {rows:[{database:state.database,read_only:state.readOnly?'on':'off'}]};
   if(q.includes('FROM flux_market.test_customer_sessions'))return {rows:state.sessionValid&&args[0]===hash(session)?[{email:state.buyer}]:[]};
   if(q.includes('FROM flux_market.test_download_consents')){assert.deepEqual(args,[sid,state.buyer,policy,policySha256,time]);return {rows:state.consent?[{orderId:sid,email:state.buyer,policyVersion:policy,acceptedAt:String(time-1),expiresAt:String(time+60),revoked:false}]:[]};}
   if(q.includes('FROM flux_market.orders'))return {rows:!state.revoked&&args[0]===sid?[{email:buyer,token_hash:tokenHash,sku,version,sha256,payment_intent:pi,amount:price,currency,object_key:'flux-titan/objects/'+sha256+'.zip'}]:[]};
   if(q.includes('FROM flux_market.test_release_assets')){assert.deepEqual(args,[sku,version,sha256,'test-owner/test-repo']);return {rows:state.ready?[{sku,version,sha256,repository:'test-owner/test-repo',releaseId:'123',assetId:'456',assetName,encryptedSha256:archive.encryptedSha256,bytes:zip.length,proofRef:'test-proof',verifiedAt:String(time)}]:[]};}
   throw Error('unexpected SQL fixture')
  }}}};
 };
 const fetchStripe=async(url,input)=>{state.stripe++;assert.equal(input.method,'GET');assert.ok(url.startsWith('https://api.stripe.com/v1/payment_intents/'));assert.equal(input.redirect,'error');
  return Response.json({object:'payment_intent',id:pi,livemode:false,status:'succeeded',amount:price,amount_received:price,currency,latest_charge:{object:'charge',id:'ch_Test1',payment_intent:pi,livemode:false,status:'succeeded',paid:true,captured:true,amount:price,amount_captured:price,currency,refunded:state.refund,disputed:false,amount_refunded:state.refund?1:0}});
 };
 const fetchRelease=async(url,input)=>{state.release++;assert.equal(url,'https://api.github.com/repos/test-owner/test-repo/releases/assets/456');assert.equal(input.redirect,'manual');
  if(input.headers.Accept==='application/vnd.github+json')return Response.json({id:456,state:'uploaded',size:encrypted.length,digest:'sha256:'+archive.encryptedSha256});
  state.changeAfterFetch?.();const bytes=Buffer.from(encrypted);if(state.corrupt)bytes[30]^=1;
  return new Response(bytes,{headers:{'Content-Length':String(bytes.length)}});
 };
 const create=(o={})=>createPreviewCommerceHandlers({env,poolFactory,fetchStripe,fetchRelease,now:()=>time,trace:x=>state.events.push(x),...o});
 const h=create();
 try{await fn({h,state,env,create,poolFactory,archive,isolated})}finally{await archive.dispose();for(let i=0;i<100;i++){if((await readdir(isolated)).length===0)break;await new Promise(r=>setTimeout(r,20))}assert.deepEqual(await readdir(isolated),[]);
  for(const [i,k] of ['TMPDIR','TEMP','TMP'].entries())prior[i]===undefined?delete process.env[k]:process.env[k]=prior[i];await rm(isolated,{recursive:true,force:true});assert.equal(state.connect,state.releaseClient);}
}
test('Preview guards deny production, undefined and other environments, same database, missing or live credentials before I/O',async()=>{
 let io=0;const poolFactory=async()=>{io++;throw Error('must not connect')};const fetchStripe=async()=>{io++;throw Error('must not call')};
 for(const env of [{},{...cfg(),VERCEL_ENV:'production',VERCEL_TARGET_ENV:'production'},{...cfg(),VERCEL_TARGET_ENV:'custom'},{...cfg(),FLUX_MARKET_PREVIEW_TEST_ENABLED:'false'},
 {...cfg(),FLUX_MARKET_TEST_DATABASE_URL:undefined},{...cfg(),FLUX_MARKET_DATABASE_URL:cfg().FLUX_MARKET_TEST_DATABASE_URL}, {...cfg(),FLUX_MARKET_TEST_STRIPE_KEY:'rkcs_live_FAKEFORUNITTESTONLY'},{...cfg(),VERCEL_URL:'evil.example.invalid'}, {...cfg(),FLUX_MARKET_TEST_POLICY_SHA256:''}]){
  const h=createPreviewCommerceHandlers({env,poolFactory,fetchStripe});assert.equal((await h.unlock(req('unlock'))).status,404);assert.equal((await h.download(req())).status,404);
 }
 assert.equal(io,0);
 const old=process.env.VERCEL_ENV;process.env.VERCEL_ENV='production';try{assert.throws(()=>previewOrigin(cfg()));const h=createPreviewCommerceHandlers({env:cfg(),poolFactory,fetchStripe});assert.equal((await h.unlock(req('unlock'))).status,404)}finally{old===undefined?delete process.env.VERCEL_ENV:process.env.VERCEL_ENV=old}
});
test('Existing V17 local-only write adapters still refuse Vercel, including Preview',()=>{
 const old=process.env.VERCEL;process.env.VERCEL='1';try{
  assert.throws(()=>createTestConsentStore({mode:'test',db:{query(){}},policyVersion:policy,policySha256,verifyAcceptance(){},verifyConfirmation(){},expiresAfterSeconds:90}));
  assert.throws(()=>createTestReleaseRegistry({mode:'test',db:{query(){}},owner:'test-owner',repo:'test-repo',verifyRemote(){}}));
  assert.throws(()=>createLocalTestDownloadHandler({mode:'test',origin:'http://127.0.0.1:12345',db:{query(){}},orderSecret,master,resolveEncrypted(){},stripeReader:{assertPaymentCurrent(){}},readConsent(){},policyVersion:policy}));
 }finally{old===undefined?delete process.env.VERCEL:process.env.VERCEL=old}
});
test('Preview unlock returns only SKU after durable consent/account/receipt and current test payment; encrypted download exact bytes',()=>fixture(async({h,state})=>{
 let r=await h.unlock(req('unlock'));assert.equal(r.status,200);assert.deepEqual(await r.json(),{unlocked:true,sku});assert.equal(state.stripe,1);assert.equal(state.release,0);
 r=await h.download(req());assert.equal(r.status,200);assert.equal(r.headers.get('Cache-Control'),'private, no-store, max-age=0');assert.equal(r.headers.get('Content-Disposition'),'attachment; filename="'+sku+'.zip"');assert.deepEqual(Buffer.from(await r.arrayBuffer()),zip);assert.equal(state.stripe,3);assert.equal(state.release,2);
 for(let i=0;i<100&&!state.events.some(x=>x.event==='preview_download_completed');i++)await new Promise(r=>setTimeout(r,10));assert.deepEqual(state.events,[{event:'preview_download_completed'}]);
}));
test('wrong origin, wrong method, invalid cookie, query, CSRF, live session or injected proof rejected before I/O',()=>fixture(async({h,state})=>{
 for(const over of [{originUrl:'https://other.vercel.app'},{method:'GET'},{headers:{Origin:'https://other.vercel.app'}},{headers:{Cookie:'flux_test_session='+session}},{headers:{Cookie:'__Host-flux_test_session='+session+'; __Host-flux_test_session='+session}},{suffix:'?session_id='+sid},{headers:{'Sec-Fetch-Site':'cross-site'}},{body:{session_id:'cs_live_fake'}},{body:{session_id:sid,email:buyer}},{body:{session_id:sid,consent:true}},{raw:'x'.repeat(1025)}]){
  const r=await h.download(req('download',over));assert.ok(r.status>=400);assert.equal((await r.arrayBuffer()).byteLength,0);
 }assert.equal(state.db,0);assert.equal(state.stripe,0);assert.equal(state.release,0);
}));
test('wrong database or non-read-only actual connection refused before Stripe and Release',()=>fixture(async({h,state})=>{
 state.readOnly=false;assert.equal((await h.unlock(req('unlock'))).status,403);state.readOnly=true;state.database='flux_market_live';assert.equal((await h.download(req())).status,403);assert.equal(state.stripe,0);assert.equal(state.release,0);
}));
test('No account, wrong buyer, absent/revoked consent, missing order, refund or unqualified registry never yields ZIP',()=>fixture(async({h,state})=>{
 state.sessionValid=false;assert.equal((await h.download(req())).status,403);state.sessionValid=true;
 state.buyer='someoneelse@example.invalid';assert.equal((await h.download(req())).status,403);state.buyer=buyer;
 state.consent=false;assert.equal((await h.download(req())).status,403);state.consent=true;
 state.revoked=true;assert.equal((await h.download(req())).status,403);state.revoked=false;
 state.refund=true;assert.equal((await h.download(req())).status,403);state.refund=false;
 state.ready=false;assert.equal((await h.unlock(req('unlock'))).status,403);assert.equal((await h.download(req())).status,403);assert.equal(state.release,0);
}));
test('ciphertext tampered, refund/session/consent/order revoked during remote IO: deny and cleanup',()=>fixture(async({h,state})=>{
 state.corrupt=true;assert.equal((await h.download(req())).status,403);state.corrupt=false;
 for(const change of [()=>state.refund=true,()=>state.sessionValid=false,()=>state.consent=false,()=>state.revoked=true]){
  state.changeAfterFetch=change;const r=await h.download(req());assert.equal(r.status,403);assert.equal((await r.arrayBuffer()).byteLength,0);
  Object.assign(state,{refund:false,sessionValid:true,consent:true,revoked:false,changeAfterFetch:null});
 }
}));
test('download cancellation releases local fixture files and quota',()=>fixture(async({h,state})=>{
 const r=await h.download(req());assert.equal(r.status,200);await r.body.cancel();for(let i=0;i<100&&!state.events.length;i++)await new Promise(r=>setTimeout(r,10));assert.deepEqual(state.events,[{event:'preview_download_interrupted'}]);
 const next=await h.unlock(req('unlock'));assert.equal(next.status,200);
}));
