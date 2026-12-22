// Local test-only HTTP boundary. Intentionally NOT under api/ or wired to a public route.
import {createReadStream} from 'node:fs';
import {pipeline} from 'node:stream/promises';
import {authenticatedTestEmail,claimWithTestSession,prepareEncryptedWithTestSession} from './accounts_v11.mjs';
import {MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
const refuse=()=>{throw Error('refused')};
const sec=()=>Math.floor(Date.now()/1000);
const route='/internal/flux/test/download';
const fixed={'Cache-Control':'private, no-store, max-age=0','Pragma':'no-cache','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'};
function sessionCookie(value){
 if(typeof value!=='string'||value.length>4096)refuse();
 const matches=value.split(';').map(x=>x.trim()).filter(x=>x.startsWith('flux_test_session='));
 if(matches.length!==1)refuse();
 const token=matches[0].slice('flux_test_session='.length);
 if(!/^[A-Za-z0-9_-]{43}$/.test(token))refuse();return token;
}
function approved(r,{id,email,policyVersion,now}){
 // Only a trusted store adapter may return this record. No browser bool.
 return r?.orderId===id&&r.email===email&&r.policyVersion===policyVersion&&
 Number.isSafeInteger(r.acceptedAt)&&r.acceptedAt<=now&&
 Number.isSafeInteger(r.expiresAt)&&r.expiresAt>now&&r.revoked===false;
}
async function requestId(req){
 if(req.headers['content-type']!=='application/json')refuse();
 const declared=req.headers['content-length'];
 if(declared!==undefined&&(!/^\d+$/.test(declared)||Number(declared)>1024))refuse();
 const parts=[];let n=0;for await(const part of req){n+=part.length;if(n>1024)refuse();parts.push(part)}
 const b=JSON.parse(Buffer.concat(parts).toString('utf8'));
 if(!b||Object.keys(b).length!==1||typeof b.id!=='string'||!/^cs_test_[A-Za-z0-9]{1,200}$/.test(b.id))refuse();
 return b.id;
}
const loopback=addr=>['127.0.0.1','::1','::ffff:127.0.0.1'].includes(addr);
const production=()=>process.env.NODE_ENV==='production'||process.env.VERCEL_ENV==='production'||Boolean(process.env.VERCEL);
export function createLocalTestDownloadHandler({mode,origin,db,orderSecret,master,resolveEncrypted,stripeReader,readConsent,policyVersion,now=sec,trace=()=>{},maxConcurrent=2,timeoutMs=120000}){
 if(mode!=='test'||production()||!/^http:\/\/127\.0\.0\.1:[1-9]\d{0,4}$/.test(origin||'')||
 !db||typeof db.query!=='function'||typeof orderSecret!=='string'||orderSecret.length<32||
 !Buffer.isBuffer(master)||master.length!==32||typeof resolveEncrypted!=='function'||
 typeof stripeReader?.assertPaymentCurrent!=='function'||typeof readConsent!=='function'||
 typeof policyVersion!=='string'||!policyVersion||typeof now!=='function'||
 !Number.isSafeInteger(maxConcurrent)||maxConcurrent<1||maxConcurrent>4||
 !Number.isSafeInteger(timeoutMs)||timeoutMs<100||timeoutMs>180000)refuse();
 let active=0;
 function record(code){try{trace({event:code})}catch{}}
 return async function localTestDownload(req,res){
  function end(status){if(!res.destroyed&&!res.headersSent)res.writeHead(status,fixed).end()}
  if(production()||!loopback(req.socket.localAddress)||!loopback(req.socket.remoteAddress)){end(403);return}
  if(req.method!=='POST'||req.url!==route){end(404);return}
  if(req.headers.origin!==origin||req.headers.host!==new URL(origin).host||req.headers.range){end(403);return}
  if(active>=maxConcurrent){end(503);return}
  active++; let result;let interrupted=false;
  const controller=new AbortController();
  const close=()=>{if(!res.writableFinished){interrupted=true;controller.abort()}};
  res.once('close',close);
  const timer=setTimeout(()=>{close();res.destroy()},timeoutMs);timer.unref?.();
  const alive=()=>{if(interrupted||res.destroyed||controller.signal.aborted)refuse()};
  try{
   const session=sessionCookie(req.headers.cookie);
   const id=await requestId(req);alive();
   const email=await authenticatedTestEmail(db,session,now());
   const consent=async()=>{const r=await readConsent({id,email,policyVersion});if(!approved(r,{id,email,policyVersion,now:now()}))refuse()};
   await consent();alive();
   const token=await claimWithTestSession(db,{session,id,orderSecret,now:now()});
   result=await prepareEncryptedWithTestSession(db,{session,id,orderSecret,token,master,resolveEncrypted,verifyPayment:(p)=>stripeReader.assertPaymentCurrent(p),now:now()});
   alive();await consent();alive();
   // V11's captured now is not adequate for long I/O. Check session again with current time.
   if(await authenticatedTestEmail(db,session,now())!==email)refuse();
   alive();
   if(!Number.isSafeInteger(result.bytes)||result.bytes<4||result.bytes>MAX_ARCHIVE_BYTES||
      !/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\.zip$/.test(result.filename))refuse();
   res.writeHead(200,{...fixed,'Content-Type':'application/zip','Content-Length':String(result.bytes),'Content-Disposition':'attachment; filename="'+result.filename+'"'});
   await pipeline(createReadStream(result.path),res,{signal:controller.signal});
   record('test_download_completed');
  }catch{
   record(interrupted?'test_download_interrupted':'test_download_refused');
   if(res.headersSent)res.destroy();else end(403);
  }finally{
   clearTimeout(timer);res.removeListener('close',close);
   try{await result?.dispose()}catch{record('test_download_cleanup_failed')}
   active--;
  }
 };
}

