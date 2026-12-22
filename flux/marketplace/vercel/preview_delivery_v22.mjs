// Server-only adapter for future protected Vercel Preview test integration.
// Intentionally no api/ wrappers: inputs required before any public route.
import {createReadStream} from 'node:fs';
import {authenticatedTestEmail,claimWithTestSession,prepareEncryptedWithTestSession} from './accounts_v11.mjs';
import {inspectTestOrderEntitlement} from './delivery_v10.mjs';
import {createPreviewConsentReader} from './consent_v17.mjs';
import {createPreviewReleaseFinder} from './release_registry_v17.mjs';
import {createStripeTestReader} from './stripe_test_reader_v16.mjs';
import {createReleaseResolver} from './release_transport_v16.mjs';
import {previewOrigin,previewCommerceConfig,createPreviewDatabase} from './preview_guard_v22.mjs';
import {MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
const fixed={'Cache-Control':'private, no-store, max-age=0','Pragma':'no-cache','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'};
const refuse=()=>{throw Error('preview commerce refused')};
const sec=()=>Math.floor(Date.now()/1000);
const route={unlock:'/api/flux-market/unlock',download:'/api/flux-market/download'};
const closed=(status=403)=>new Response(null,{status,headers:fixed});
const sessionFromCookie=h=>{
 if(typeof h!=='string'||h.length>4096)refuse();
 const rows=h.split(';').map(x=>x.trim()).filter(x=>x.startsWith('__Host-flux_test_session='));
 if(rows.length!==1)refuse();
 const token=rows[0].slice('__Host-flux_test_session='.length);
 if(!/^[A-Za-z0-9_-]{43}$/.test(token))refuse();return token;
};
async function readId(req){
 if(req.headers.get('content-type')!=='application/json')refuse();
 const declared=req.headers.get('content-length');
 if(declared!==null&&(!/^\d+$/.test(declared)||Number(declared)>1024))refuse();
 if(!req.body)refuse();let size=0;const chunks=[];const stream=req.body.getReader();
 try{for(;;){const {done,value}=await stream.read();if(done)break;size+=value.byteLength;if(size>1024){await stream.cancel();refuse()}chunks.push(Buffer.from(value))}}
 finally{stream.releaseLock()}
 const b=JSON.parse(Buffer.concat(chunks).toString('utf8'));
 if(!b||Object.keys(b).length!==1||typeof b.session_id!=='string'||!/^cs_test_[A-Za-z0-9]{1,200}$/.test(b.session_id))refuse();
 return b.session_id;
}
const matches=(r,{id,email,policyVersion,now})=>r?.orderId===id&&r.email===email&&r.policyVersion===policyVersion&&
 Number.isSafeInteger(r.acceptedAt)&&r.acceptedAt<=now&&Number.isSafeInteger(r.expiresAt)&&r.expiresAt>now&&r.revoked===false;
const same=(a,b)=>Object.keys(a).every(k=>a[k]===b[k]);
// Test overrides are server-code seams only, never populated from HTTP.
// The default path uses real read-only PostgreSQL, actual Stripe GETs and
// GitHub encrypted Release asset bytes verified by V16.
export function createPreviewCommerceHandlers({env=process.env,poolFactory,fetchStripe=fetch,fetchRelease=fetch,now=sec,trace=()=>{}}={}){
 let cfg,db,stripe,consents,findRelease,resolveEncrypted;
 try{
  cfg=previewCommerceConfig(env);
  db=createPreviewDatabase({env,poolFactory});
  consents=createPreviewConsentReader({env,db,policyVersion:cfg.policyVersion,policySha256:cfg.policySha256,now});
  findRelease=createPreviewReleaseFinder({env,db,owner:cfg.owner,repo:cfg.repo});
  stripe=createStripeTestReader({apiKey:cfg.apiKey,fetchImpl:fetchStripe,timeoutMs:30_000});
  resolveEncrypted=createReleaseResolver({owner:cfg.owner,repo:cfg.repo,findRelease,fetchImpl:fetchRelease,timeoutMs:30_000});
 }catch{return {unlock:async()=>closed(404),download:async()=>closed(404)}}
 let active=0; // Per-instance only. Deployment-wide quotas remain obligatory.
 const record=event=>{try{trace({event})}catch{}};
 return {unlock:req=>handle(req,'unlock'),download:req=>handle(req,'download')};
 async function handle(req,kind){
  let result,releaseSlot=false,detach=()=>{},cleaned=false;
  const alive=()=>{if(req.signal.aborted||previewOrigin(env)!==cfg.origin)refuse()};
  const cleanup=async()=>{if(cleaned)return;cleaned=true;detach();try{await result?.dispose()}finally{if(releaseSlot)active--}};
  try{
   if(previewOrigin(env)!==cfg.origin)return closed(404);
   const url=new URL(req.url);
   if(req.method!=='POST'||url.origin!==cfg.origin||url.pathname!==route[kind]||url.search||url.hash)return closed(404);
   if(req.headers.get('origin')!==cfg.origin||req.headers.has('range')||
      (req.headers.has('sec-fetch-site')&&req.headers.get('sec-fetch-site')!=='same-origin'))return closed();
   if(active>=1)return closed(503);active++;releaseSlot=true;alive();
   const session=sessionFromCookie(req.headers.get('cookie')),id=await readId(req);
   const email=await authenticatedTestEmail(db,session,now());alive();
   const consent=async()=>{const r=await consents({id,email,policyVersion:cfg.policyVersion});
    if(!matches(r,{id,email,policyVersion:cfg.policyVersion,now:now()}))refuse()};
   await consent();alive();
   if(kind==='unlock'){
    const order=async()=>inspectTestOrderEntitlement(db,{id,authenticatedEmail:email,orderSecret:cfg.orderSecret});
    const first=await order();
    const identity={sku:first.sku,version:first.version,sha256:first.sha256};
    const asset=await findRelease(identity);if(!asset)refuse();
    if(await stripe.assertPaymentCurrent(first)!==true)refuse();alive();
    await consent();if(await authenticatedTestEmail(db,session,now())!==email||!same(first,await order()))refuse();
    const after=await findRelease(identity);if(!after||!same(asset,after))refuse();
    // This confirms current eligibility/registered asset, not actual remote I/O;
    // the download independently rechecks and authenticates the real bytes.
    alive();await cleanup();return Response.json({unlocked:true,sku:first.sku},{headers:fixed});
   }
   const token=await claimWithTestSession(db,{session,id,orderSecret:cfg.orderSecret,now:now()});
   result=await prepareEncryptedWithTestSession(db,{session,id,orderSecret:cfg.orderSecret,token,master:cfg.master,
    resolveEncrypted,verifyPayment:p=>stripe.assertPaymentCurrent(p),now:now()});alive();
   await consent();if(await authenticatedTestEmail(db,session,now())!==email)refuse();alive();
   if(!Number.isSafeInteger(result.bytes)||result.bytes<4||result.bytes>MAX_ARCHIVE_BYTES||
     !/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\.zip$/.test(result.filename))refuse();
   // Plaintext has already authenticated and hashed in V16. Stream the verified
   // temp file only; cancel/error always release the file and local quota.
   const reader=createReadStream(result.path)[Symbol.asyncIterator]();
   let done=false;
   const finish=async event=>{if(done)return;done=true;try{await reader.return?.()}finally{await cleanup();record(event)}};
   let controllerRef;
   const abort=()=>{if(!done){try{controllerRef?.error(Error('request interrupted'))}catch{};void finish('preview_download_interrupted').catch(()=>{})}};
   req.signal.addEventListener('abort',abort,{once:true});detach=()=>req.signal.removeEventListener('abort',abort);
   const body=new ReadableStream({
    start(c){controllerRef=c;if(req.signal.aborted)abort()},
    async pull(c){
     try{if(done)return;alive();const x=await reader.next();if(done)return;alive();
      if(x.done){await finish('preview_download_completed');c.close()}else c.enqueue(x.value);
     }catch(e){try{c.error(e)}finally{await finish('preview_download_refused')}}
    },
    cancel(){return finish('preview_download_interrupted')}
   });
   return new Response(body,{status:200,headers:{...fixed,'Content-Type':'application/zip','Content-Length':String(result.bytes),'Content-Disposition':'attachment; filename="'+result.filename+'"'}});
  }catch{await cleanup().catch(()=>{});record('preview_request_refused');return closed()}
 }
}
