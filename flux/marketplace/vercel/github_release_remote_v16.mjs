import {createHash} from 'node:crypto';

// For use only by publishEncryptedBatch after its authenticated local staging.
// A dedicated fine-grained PAT / installation token must be restricted to the
// selected repository and Contents:write. Scope cannot be proven from its text.
const SHA=/^[a-f0-9]{64}$/;
const NAME=/^[a-f0-9]{64}\.fluxenc$/;
const LIMIT=64*1024*1024+36;
const positive=n=>Number.isSafeInteger(n)&&n>0;
const bounded=n=>positive(n)&&n>=40&&n<=LIMIT;
function stop(){throw Error('Release transport refused; re-list before any retry')}
async function json(response,status,max){
 if(response.status!==status||!response.body)stop();
 let size=0;const chunks=[];
 for await(const part of response.body){size+=part.byteLength;if(size>max)stop();chunks.push(Buffer.from(part))}
 try{return JSON.parse(Buffer.concat(chunks).toString('utf8'))}catch{stop()}
}
export function createGithubReleaseRemote({owner,repo,releaseId,token,allowWrite=false,fetchImpl=fetch,timeoutMs=60_000}={}){
 if(!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner||'')||
 !/^[A-Za-z0-9_.-]{1,100}$/.test(repo||'')||repo==='.'||repo==='..'||
 !positive(releaseId)||typeof token!=='string'||!/^(github_pat_|ghs_)[A-Za-z0-9_]{10,250}$/.test(token)||
 typeof fetchImpl!=='function'||typeof allowWrite!=='boolean'||!positive(timeoutMs)||timeoutMs<100||timeoutMs>120000)stop();
 const base='https://api.github.com/repos/'+owner+'/'+repo+'/releases';
 const release=base+'/'+releaseId;
 const upload='https://uploads.github.com/repos/'+owner+'/'+repo+'/releases/'+releaseId+'/assets';
 const membership=new Map();
 let listed=false,writable=false,inFlight=false;
 function same(id){if(id!==releaseId)stop()}
 async function request(url,method='GET',body){
  const headers={Accept:'application/vnd.github+json',Authorization:'Bearer '+token,'X-GitHub-Api-Version':'2022-11-28'};
  if(body){headers['Content-Type']='application/octet-stream';headers['Content-Length']=String(body.length)}
  try{return await fetchImpl(url,{method,headers,body,redirect:'error',signal:AbortSignal.timeout(timeoutMs)})}catch{stop()}
 }
 function validMeta(a){
  return a&&positive(a.id)&&typeof a.name==='string'&&a.name.length>0&&a.name.length<=255&&
   Number.isSafeInteger(a.size)&&a.size>=0&&a.url===base+'/assets/'+a.id;
 }
 function matches(a,{assetId,name,size,sha256}){
  return validMeta(a)&&a.id===assetId&&a.name===name&&a.size===size&&a.state==='uploaded'&&
   a.content_type==='application/octet-stream'&&a.digest==='sha256:'+sha256;
 }
 async function listAssets(id){
  same(id);if(inFlight)stop();inFlight=true;listed=false;writable=false;membership.clear();
  try{
   const r=await json(await request(release),200,8*1024*1024);
   if(r.id!==releaseId||r.url!==release||r.assets_url!==release+'/assets'||
      r.upload_url!==upload+'{?name,label}'||r.draft!==false||
      typeof r.published_at!=='string'||!Number.isFinite(Date.parse(r.published_at)))stop();
   writable=r.immutable!==true;
   const ids=new Set();
   for(let page=1;page<=11;page++){
    const a=await json(await request(release+'/assets?per_page=100&page='+page),200,1024*1024);
    if(!Array.isArray(a)||a.length>100)stop();
    for(const obj of a){if(!validMeta(obj)||ids.has(obj.id)||membership.has(obj.name)||membership.size>=1000)stop();ids.add(obj.id);membership.set(obj.name,obj)}
    if(a.length<100)break;
   }
   listed=true;return [...membership.values()].map(({id,name,size})=>({id,name,size}));
  }finally{inFlight=false}
 }
 async function uploadEncrypted({releaseId:id,name,size,encryptedSha256,openStream}={}){
  same(id);if(inFlight||!allowWrite||!listed||!writable||membership.has(name)||membership.size>=1000||
    typeof name!=='string'||!NAME.test(name)||!bounded(size)||typeof encryptedSha256!=='string'||
    !SHA.test(encryptedSha256)||typeof openStream!=='function')stop();
  inFlight=true;listed=false;
  try{
   // Verify bytes and magic before the POST; only one bounded ciphertext
   // buffer in memory. Authenticity was checked by publishEncryptedBatch.
   const body=Buffer.alloc(size);let offset=0;const h=createHash('sha256');
   for await(const chunk of openStream()){
    if(!(chunk instanceof Uint8Array)||offset+chunk.byteLength>size)stop();
    body.set(chunk,offset);h.update(chunk);offset+=chunk.byteLength;
   }
   if(offset!==size||body.subarray(0,8).toString('ascii')!=='FLUXENC1'||h.digest('hex')!==encryptedSha256)stop();
   const a=await json(await request(upload+'?name='+encodeURIComponent(name),'POST',body),201,64*1024);
   if(!matches(a,{assetId:a?.id,name,size,sha256:encryptedSha256})||
      [...membership.values()].some(x=>x.id===a.id))stop();
   membership.set(name,a);listed=true;return {id:a.id,name,size};
  }finally{inFlight=false}
 }
 async function verifyAsset({releaseId:id,assetId,name,size,sha256}={}){
  same(id);if(inFlight||!listed||!positive(assetId)||typeof name!=='string'||!NAME.test(name)||
   !bounded(size)||typeof sha256!=='string'||!SHA.test(sha256)||membership.get(name)?.id!==assetId)stop();
  inFlight=true;
  try{
   const a=await json(await request(base+'/assets/'+assetId),200,64*1024);
   if(!matches(a,{assetId,name,size,sha256}))stop();
   return true;
  }catch{listed=false;stop()}finally{inFlight=false}
 }
 return Object.freeze({listAssets,uploadEncrypted,verifyAsset});
}
