import {lstat,realpath,open,mkdir,mkdtemp,link,rm} from 'node:fs/promises';
import {constants} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {basename,dirname,join,resolve} from 'node:path';
import {createHash} from 'node:crypto';
import {publishEncryptedBatch} from './release_transport_v16.mjs';
import {createGithubReleaseRemote} from './github_release_remote_v16.mjs';
import {MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';

// Explicit operator: encrypted public Releases, no catalogue/sales changes.
// Existing private review records remain authoritative; --apply additionally
// authorizes the configured encrypted GitHub destination, not a clear ZIP.
const SHA=/^[a-f0-9]{64}$/;
const SKU=/^FLUX-[A-Z0-9-]{1,122}$/;
const hash=x=>createHash('sha256').update(x).digest('hex');
const key=(sku,sha)=>sku+'|'+sha;
const id=(sku,version,sha)=>hash(JSON.stringify([sku,version,sha]));
const predicates=['runtime_test','business_review','privacy_review','license_review','documentation_review'];
const transfers=['cloud_transfer_authorized','privacy_review','ip_disclosure_review'];
const reject=()=>{throw Error('Encrypted release preparation refused')};
const pos=n=>Number.isSafeInteger(n)&&n>0;
const identity=x=>x&&typeof x.sku==='string'&&SKU.test(x.sku)&&typeof x.sha256==='string'&&SHA.test(x.sha256);
const same=(a,b)=>a&&b&&Object.keys(a).length===Object.keys(b).length&&Object.keys(b).every(k=>a[k]===b[k]);
async function exists(p){try{return await lstat(p)}catch(e){if(e.code==='ENOENT')return null;throw e}}
async function directory(p){const s=await lstat(p);if(!s.isDirectory()||s.isSymbolicLink()||await realpath(p)!==p)reject();}
async function readJson(p,{optional=false,max=16_000_000}={}){
 const s=await exists(p);if(!s&&optional)return null;
 if(!s||!s.isFile()||s.isSymbolicLink()||s.size>max||await realpath(p)!==p)reject();
 const h=await open(p,constants.O_RDONLY|(process.platform==='win32'?0:(constants.O_NOFOLLOW||0)));
 try{
  const fresh=await h.stat();if(fresh.dev!==s.dev||fresh.ino!==s.ino||fresh.size!==s.size)reject();
  const data=Buffer.alloc(s.size+1);let off=0;
  while(off<data.length){const {bytesRead}=await h.read(data,off,data.length-off,null);if(!bytesRead)break;off+=bytesRead}
  if(off!==s.size)reject();
  return JSON.parse(data.subarray(0,off).toString('utf8'));
 }finally{await h.close()}
}
function index(doc,type){
 if(!doc||doc.schema!==1||!Array.isArray(doc.items)||doc.items.length>10000)reject();
 const map=new Map();
 for(const x of doc.items){
  if(!x||typeof x.sku!=='string'||!/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,180}$/.test(x.sku)||typeof x.sha256!=='string'||!SHA.test(x.sha256))reject();
  const k=key(x.sku,x.sha256);if(map.has(k))reject();
  if(type==='review'&&(typeof x.version!=='string'||!/^[A-Za-z0-9_.-]{1,80}$/.test(x.version)||
   !pos(x.price_cents)||x.price_cents>2147483647||typeof x.currency!=='string'||!/^[a-z]{3}$/.test(x.currency)))reject();
  map.set(k,x);
 }
 return map;
}
function exactReceipt(r,sku,sha,filename){
 return r&&Object.keys(r).length===8&&r.format==='FLUXENC1'&&r.sku===sku&&r.version==='v1'&&r.sha256===sha&&
  typeof r.encryptedSha256==='string'&&SHA.test(r.encryptedSha256)&&pos(r.bytes)&&r.bytes>=40&&r.bytes<=MAX_ARCHIVE_BYTES+36&&
  r.file===filename+'.fluxenc'&&r.paymentEnabled===false;
}
function recordFor(candidate,owner,repo,releaseId,assetId){
 const r=candidate.receipt,v=candidate.review;
 return {schema:1,owner,repo,releaseId,assetId,sku:r.sku,version:r.version,sha256:r.sha256,
  encryptedSha256:r.encryptedSha256,bytes:r.bytes-36,file:r.file,price_cents:v.price_cents,currency:v.currency,paymentEnabled:false};
}
async function installRecord(registry,filename,record){
 await directory(registry);
 const dest=join(registry,filename+'.json'),temp=await mkdtemp(join(registry,'.record-'));
 try{
  const p=join(temp,'object');const h=await open(p,'wx',0o600);
  try{await h.writeFile(JSON.stringify(record,null,2)+'\n');await h.sync()}finally{await h.close()}
  try{await link(p,dest)}catch(e){if(e.code!=='EEXIST')throw e}
  if(!same(await readJson(dest,{max:8192}),record))reject();
 }finally{await rm(temp,{recursive:true,force:true})}
}
export async function runEncryptedRelease(args,env,{fetchImpl=fetch}={}){
 if(!Array.isArray(args)||![1,2].includes(args.length)||(args.length===2&&args[1]!=='--apply'))reject();
 const apply=args[1]==='--apply',state=resolve(args[0]);await directory(state);
 if(basename(state)==='commerce-staging')reject();
 for(let p=state;;p=dirname(p)){if(await exists(join(p,'.git')))reject();if(dirname(p)===p)break}
 const owner=env.FLUX_GITHUB_RELEASE_OWNER,repo=env.FLUX_GITHUB_RELEASE_REPO,releaseId=Number(env.FLUX_GITHUB_RELEASE_ID);
 const maxItems=Number(env.FLUX_GITHUB_RELEASE_MAX_ITEMS||'10'),maxBytes=Number(env.FLUX_GITHUB_RELEASE_MAX_BYTES||String(80*1024*1024));
 if(typeof owner!=='string'||!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner)||
  typeof repo!=='string'||!/^[A-Za-z0-9_.-]{1,100}$/.test(repo)||repo==='.'||repo==='..'||
  !pos(releaseId)||!pos(maxItems)||maxItems>50||!pos(maxBytes)||maxBytes>256*1024*1024)reject();
 const secret=env.FLUX_ARCHIVE_MASTER_HEX;
 if(typeof secret!=='string'||!/^[a-fA-F0-9]{64}$/.test(secret))reject();
 const master=Buffer.from(secret,'hex');
 try{
  if(apply&&env.FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED!=='true')reject();
  // Only instantiate an authenticated transport in apply mode.
  const remote=apply?createGithubReleaseRemote({owner,repo,releaseId,token:env.FLUX_GITHUB_RELEASE_TOKEN,allowWrite:true,fetchImpl}):undefined;
  const staging=join(state,'commerce-staging'),encrypted=join(staging,'encrypted'),registry=join(staging,'encrypted-release-registry');
  await directory(staging);await directory(encrypted);
  const registryExists=await exists(registry);if(registryExists)await directory(registry);
  const localManifest=join(staging,'delivery-staging.json');
  const manifest=await readJson(await exists(localManifest)?localManifest:join(state,'delivery-staging.json'));
  if(!manifest||manifest.schema!==1||manifest.commercial_release!==false||manifest.payment_activation!==false||
   !Array.isArray(manifest.items)||manifest.items.length>10000)reject();
  const reviews=index(await readJson(join(state,'blob-release-reviews.json'),{optional:true})||{schema:1,items:[]},'review');
  const approvals=index(await readJson(join(state,'blob-transfer-approvals.json'),{optional:true})||{schema:1,items:[]},'transfer');
  const counts={},count=s=>counts[s]=(counts[s]||0)+1,candidates=[],selectedById=new Map(),seen=new Set();
  for(const x of manifest.items){
   if(!x||typeof x!=='object')reject();if(x.status!=='staged_exact_zip')continue;
   if(typeof x.sku!=='string'||!/^[A-Z0-9-]{1,185}$/.test(x.sku)||typeof x.sha256!=='string'||!SHA.test(x.sha256)||seen.has(x.sku)||x.object_key!=='objects/'+x.sha256+'.zip'||x.sale_enabled!==false||x.commercial_review_required!==true)reject();
   seen.add(x.sku);
   if(!identity(x)){count('unsupported_identity');continue}
   const k=key(x.sku,x.sha256),r=reviews.get(k),a=approvals.get(k);
   if(!a||!transfers.every(n=>a[n]===true)){count('awaiting_transfer_approval');continue}
   if(!r||r.version!=='v1'||!predicates.every(n=>r[n]===true)||typeof r.evidence_ref!=='string'||!r.evidence_ref.trim()){
    count('awaiting_commercial_review');continue
   }
   const filename=id(x.sku,r.version,x.sha256);
   const receipt=await readJson(join(encrypted,filename+'.json'),{optional:true,max:8192});
   if(!receipt){count('awaiting_encryption');continue}
   if(!exactReceipt(receipt,x.sku,x.sha256,filename))reject();
   const path=join(encrypted,receipt.file);const fs=await lstat(path);
   if(!fs.isFile()||fs.isSymbolicLink()||fs.size!==receipt.bytes||await realpath(path)!==path)reject();
   const review={sku:r.sku,version:r.version,sha256:r.sha256,evidence_ref:r.evidence_ref,price_cents:r.price_cents,currency:r.currency,
    runtime_test:r.runtime_test,business_review:r.business_review,privacy_review:r.privacy_review,license_review:r.license_review,documentation_review:r.documentation_review,
    cloud_transfer_authorized:a.cloud_transfer_authorized,ip_disclosure_review:a.ip_disclosure_review};
   const c={receipt,review,path,stagingRoot:encrypted};
   const old=registryExists?await readJson(join(registry,filename+'.json'),{optional:true,max:8192}):null;
   if(old){if(!pos(old.assetId)||!pos(old.releaseId)||!same(old,recordFor(c,owner,repo,old.releaseId,old.assetId)))reject();
    // Historical verification only; never allow these rows to starve new candidates.
    count('previously_registered');continue
   }
   // The immutable verification receipt is not a commercial publication marker.
   candidates.push(c);selectedById.set(filename,c);count('ready');
  }
  if(!candidates.length)return {status:apply?'no_new_candidates':'preview',counts,selected:0,verified:0,uploaded:0,paymentEnabled:false,catalogueChanged:false};
  const result=await publishEncryptedBatch({candidates,releaseId,master,remote,apply,maxItems,maxBytes});
  if(!apply)return {status:'preview',counts,selected:result.selected,verified:0,uploaded:0,paymentEnabled:false,catalogueChanged:false};
  if(result.verified.length){
   // A concurrent creator must be a regular private directory as well.
   try{await mkdir(registry,{mode:0o700})}catch(e){if(e.code!=='EEXIST')throw e}
   await directory(registry);
   for(const v of result.verified){
    const filename=id(v.sku,v.version,v.sha256),c=selectedById.get(filename);
    if(!c||!pos(v.assetId)||v.paymentEnabled!==false)reject();
    await installRecord(registry,filename,recordFor(c,owner,repo,releaseId,v.assetId));
   }
  }
  return {status:result.status,counts,selected:result.selected,verified:result.verified.length,uploaded:result.verified.filter(x=>!x.reused).length,paymentEnabled:false,catalogueChanged:false};
 }finally{master.fill(0)}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 try{console.log(JSON.stringify(await runEncryptedRelease(process.argv.slice(2),process.env)))}
 catch{console.error('Encrypted release preparation refused or deferred. No payment activated.');process.exitCode=1}
}
