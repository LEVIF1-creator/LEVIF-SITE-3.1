import {createHash} from 'node:crypto';
import {mkdtemp,rm} from 'node:fs/promises';
import {createWriteStream} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {Transform,Readable} from 'node:stream';
import {pipeline} from 'node:stream/promises';
import {MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';

// Public encrypted Release assets only. Registry is trusted server-side data.
// No credentials are needed or forwarded. No uploads, release creation, or
// retry loops. A network failure or rate limit stops the single operation.
const REDIRECT_HOSTS=new Set(['release-assets.githubusercontent.com','objects.githubusercontent.com']);
const SHA=/^[a-f0-9]{64}$/;
function refuse(){throw Error('Release unavailable or mismatched')}
function identity(q,r){
 if(!q||!r||q.sku!==r.sku||q.version!==r.version||q.sha256!==r.sha256||
 !SHA.test(r.sha256||'')||!SHA.test(r.encryptedSha256||'')||
 !Number.isSafeInteger(r.assetId)||r.assetId<=0||
 !Number.isSafeInteger(r.bytes)||r.bytes<4||r.bytes>MAX_ARCHIVE_BYTES)refuse();
}
async function request(fetchImpl,url,accept,signal){
 return fetchImpl(url,{headers:{Accept:accept,'X-GitHub-Api-Version':'2022-11-28'},redirect:'manual',signal});
}
export function createReleaseResolver({owner,repo,findRelease,fetchImpl=fetch,timeoutMs=25_000}){
 if(!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner||'')||
 !/^[A-Za-z0-9_.-]{1,100}$/.test(repo||'')||
 typeof findRelease!=='function'||typeof fetchImpl!=='function'||
 !Number.isSafeInteger(timeoutMs)||timeoutMs<100||timeoutMs>120_000)refuse();
 return async function resolveEncrypted(query){
  const r=await findRelease(query);identity(query,r);
  const api='https://api.github.com/repos/'+owner+'/'+repo+'/releases/assets/'+r.assetId;
  const signal=AbortSignal.timeout(timeoutMs);
  const size=r.bytes+36;
  const meta=await request(fetchImpl,api,'application/vnd.github+json',signal);
  if(meta.status!==200)refuse();
  // Bound metadata; API response should be small.
  const chunks=[];let n=0;if(!meta.body)refuse();
  for await(const part of meta.body){n+=part.length;if(n>64*1024)refuse();chunks.push(Buffer.from(part));}
  const parsed=JSON.parse(Buffer.concat(chunks).toString('utf8'));
  if(parsed.id!==r.assetId||parsed.state!=='uploaded'||parsed.size!==size||
      (parsed.digest!=null&&parsed.digest!=='sha256:'+r.encryptedSha256))refuse();
  let response=await request(fetchImpl,api,'application/octet-stream',signal);
  if(response.status===302){
   const loc=response.headers.get('location');if(!loc)refuse();
   let u;try{u=new URL(loc)}catch{refuse()}
   if(u.protocol!=='https:'||u.port||u.username||u.password||!REDIRECT_HOSTS.has(u.hostname))refuse();
   // No GitHub API headers or credentials on the redirect.
   response=await fetchImpl(u.href,{redirect:'manual',signal});
  }
  if(response.status!==200||!response.body)refuse();
  const length=response.headers.get('content-length');
  if(length!==null&&(!/^\d+$/.test(length)||Number(length)!==size))refuse();
  const dir=await mkdtemp(join(tmpdir(),'flux-release-'));const path=join(dir,'archive.fluxenc');
  try{
   let read=0;const digest=createHash('sha256');const check=new Transform({transform(chunk,_,cb){read+=chunk.length;if(read>size)return cb(Error('Release too large'));digest.update(chunk);cb(null,chunk)}});
   await pipeline(Readable.fromWeb(response.body),check,createWriteStream(path,{flags:'wx',mode:0o600}));
   if(read!==size||digest.digest('hex')!==r.encryptedSha256)refuse();
   return {sku:r.sku,version:r.version,sha256:r.sha256,bytes:r.bytes,path,dispose:()=>rm(dir,{recursive:true,force:true})};
  }catch(e){await rm(dir,{recursive:true,force:true});throw e;}
 };
}

// A single existing release, bounded batch. No automatic creation of releases,
// no public ZIP, no live payments. "preview" has zero API calls. The real
// upload adapter must be separately authorized/configured and honor provider
// limits. An uncertain upload stops; a later run re-lists before any write.
export async function publishEncryptedBatch({candidates,releaseId,master,remote,apply=false,maxItems=10,maxBytes=32*1024*1024}){
 const {lstat,realpath}=await import('node:fs/promises');
 const {resolve,dirname}=await import('node:path');
 const {createReadStream}=await import('node:fs');
 const {decryptFileVerified}=await import('./verified_transport_v16.mjs');
 if(!Array.isArray(candidates)||candidates.length>10000||!Number.isSafeInteger(releaseId)||releaseId<=0||
    !Number.isSafeInteger(maxItems)||maxItems<1||maxItems>50||!Number.isSafeInteger(maxBytes)||maxBytes<1||maxBytes>256*1024*1024)refuse();
 const ready=[],seen=new Set();
 for(const x of candidates){
  const r=x?.receipt,review=x?.review;
  if(!r||!review||r.format!=='FLUXENC1'||r.paymentEnabled!==false||
     typeof r.sku!=='string'||typeof r.version!=='string'||!SHA.test(r.sha256||'')||!SHA.test(r.encryptedSha256||'')||
     !Number.isSafeInteger(r.bytes)||r.bytes<40||r.bytes>MAX_ARCHIVE_BYTES+36||
     review.sku!==r.sku||review.version!==r.version||review.sha256!==r.sha256||
     !['runtime_test','business_review','privacy_review','license_review','documentation_review','cloud_transfer_authorized','ip_disclosure_review'].every(k=>review[k]===true)||
     typeof review.evidence_ref!=='string'||!review.evidence_ref.trim())refuse();
  const id=createHash('sha256').update(JSON.stringify([r.sku,r.version,r.sha256])).digest('hex');
  if(r.file!==id+'.fluxenc'||seen.has(id)||typeof x.path!=='string'||
     typeof x.stagingRoot!=='string')refuse();
  seen.add(id);const path=resolve(x.path),root=resolve(x.stagingRoot);
  if(dirname(path)!==root||path!==join(root,r.file)||await realpath(root)!==root||await realpath(path)!==path)refuse();
  ready.push({path,receipt:r});
 }
 const selected=[];let total=0;
 for(const x of ready){if(selected.length===maxItems||total+x.receipt.bytes>maxBytes)continue;selected.push(x);total+=x.receipt.bytes}
 // Snapshot only the bounded selection into a private directory. The exact
 // authenticated ciphertext subsequently read by the adapter cannot be swapped
 // by a concurrent rename of the staging source.
 const batch=await mkdtemp(join(tmpdir(),'flux-batch-'));
 try{
 for(const x of selected){
  const rec=x.receipt,st=await lstat(x.path);
  if(!st.isFile()||st.isSymbolicLink()||st.size!==rec.bytes)refuse();
  const copy=join(batch,rec.file);let count=0;const digest=createHash('sha256');
  const check=new Transform({transform(chunk,_,cb){count+=chunk.length;if(count>rec.bytes)return cb(Error('Release too large'));digest.update(chunk);cb(null,chunk)}});
  await pipeline(createReadStream(x.path),check,createWriteStream(copy,{flags:'wx',mode:0o600}));
  if(count!==rec.bytes||digest.digest('hex')!==rec.encryptedSha256)refuse();
  const plain=await decryptFileVerified({source:copy,master,sku:rec.sku,version:rec.version,sha256:rec.sha256,bytes:rec.bytes-36});
  await plain.dispose();x.path=copy;
 }
 if(!apply)return {status:'preview',eligible:ready.length,selected:selected.length,bytes:total,uploaded:0};
 if(!remote||typeof remote.listAssets!=='function'||typeof remote.uploadEncrypted!=='function'||typeof remote.verifyAsset!=='function')refuse();
 const assets=await remote.listAssets(releaseId);
 if(!Array.isArray(assets)||assets.length>1000)refuse();
 const existing=new Map();
 for(const obj of assets){if(typeof obj.name!=='string'||existing.has(obj.name))refuse();existing.set(obj.name,obj)}
 const output=[];
 for(const x of selected){
  const rec=x.receipt;let obj=existing.get(rec.file),reused=Boolean(obj);
  if(!obj){
   if(existing.size>=1000)break;
   // The adapter gets exactly one bounded ciphertext stream and identity;
   // it must not log/store tokens, follow redirects or upload another file.
   obj=await remote.uploadEncrypted({releaseId,name:rec.file,size:rec.bytes,encryptedSha256:rec.encryptedSha256,openStream:()=>createReadStream(x.path)});
  }
  if(!obj||obj.name!==rec.file||obj.size!==rec.bytes||!Number.isSafeInteger(obj.id)||obj.id<=0||
     !(await remote.verifyAsset({releaseId,assetId:obj.id,name:rec.file,size:rec.bytes,sha256:rec.encryptedSha256})))refuse();
  existing.set(rec.file,obj);output.push({sku:rec.sku,version:rec.version,sha256:rec.sha256,assetId:obj.id,reused,paymentEnabled:false});
 }
 return {status:'verified_encrypted_assets',eligible:ready.length,selected:selected.length,verified:output};
 }finally{await rm(batch,{recursive:true,force:true})}
}
