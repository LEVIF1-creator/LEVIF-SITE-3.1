// Test-only adapter for V16 createReleaseResolver({owner,repo,findRelease}).
// Never publishes assets or activates offers. The verifier must independently
// retrieve trusted remote metadata AND hash the actual encrypted asset bytes.
import {createHash} from 'node:crypto';
import {MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
import {previewOrigin} from './preview_guard_v22.mjs';
import {createReleaseResolver} from './release_transport_v16.mjs';
const refuse=()=>{throw Error('test release registry refused')};
const sha=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const sku=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(x);
const version=x=>typeof x==='string'&&/^[A-Za-z0-9_.-]{1,64}$/.test(x);
const positive=x=>Number.isSafeInteger(x)&&x>0;
const ref=x=>typeof x==='string'&&/^[A-Za-z0-9_.:-]{1,128}$/.test(x);
const prod=()=>process.env.NODE_ENV==='production'||process.env.VERCEL_ENV==='production'||Boolean(process.env.VERCEL);
const sec=()=>Math.floor(Date.now()/1000);
const core=(x,y)=>['sku','version','sha256','repository','releaseId','assetId','assetName','encryptedSha256','bytes'].every(k=>x[k]===y[k]);
const name=x=>createHash('sha256').update(JSON.stringify([x.sku,x.version,x.sha256])).digest('hex')+'.fluxenc';
function normal(row){
 return row&&{...row,releaseId:Number(row.releaseId),assetId:Number(row.assetId),bytes:Number(row.bytes),verifiedAt:Number(row.verifiedAt)};
}
const identity=x=>x&&sku(x.sku)&&version(x.version)&&sha(x.sha256);
async function lookupRelease(db,repository,q){
  if(!identity(q))return null;
  const {rows:[r]}=await db.query(`SELECT a.sku,a.version,a.sha256,a.repository,a.release_id::text AS "releaseId",
   a.asset_id::text AS "assetId",a.asset_name AS "assetName",a.encrypted_sha256 AS "encryptedSha256",
   a.plaintext_bytes AS bytes,a.proof_ref AS "proofRef",a.verified_at::text AS "verifiedAt"
   FROM flux_market.test_release_assets a JOIN flux_market.releases r USING(sku,version)
   WHERE a.sku=$1 AND a.version=$2 AND a.sha256=$3 AND a.repository=$4 AND r.sha256=a.sha256 AND r.verified`,
   [q.sku,q.version,q.sha256,repository]);
  const out=normal(r);
  if(!out)return null;
  if(!identity(out)||out.repository!==repository||!positive(out.assetId)||!positive(out.releaseId)||
    !Number.isSafeInteger(out.bytes)||out.bytes<4||out.bytes>MAX_ARCHIVE_BYTES||!sha(out.encryptedSha256)||
    out.assetName!==name(out)||!ref(out.proofRef)||!positive(out.verifiedAt))refuse();
  // Exact V16 resolver data plus audit metadata. No URL/token/path.
  return out;
}
// Read-only lookup for the separate Preview test database. Remote evidence
// registration stays local-only; no release or offer can be published here.
export function createPreviewReleaseFinder({env=process.env,db,owner,repo}){
 previewOrigin(env);
 if(!db||typeof db.query!=='function'||typeof owner!=='string'||!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner)||
  typeof repo!=='string'||!/^[A-Za-z0-9_.-]{1,100}$/.test(repo)||repo==='.'||repo==='..')refuse();
 const repository=(owner+'/'+repo).toLowerCase();
 return async q=>{previewOrigin(env);return lookupRelease(db,repository,q)};
}
// Read back the exact public encrypted asset, without credentials or writes.
// The local receipt alone is not proof of remote membership or bytes.
export function createGithubTestReleaseVerifier({owner,repo,fetchImpl=fetch,now=sec}){
 if(prod()||typeof owner!=='string'||!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner)||
 typeof repo!=='string'||!/^[A-Za-z0-9_.-]{1,100}$/.test(repo)||repo==='.'||repo==='..'||
 typeof fetchImpl!=='function'||typeof now!=='function')refuse();
 const repository=(owner+'/'+repo).toLowerCase();
 const base='https://api.github.com/repos/'+owner+'/'+repo+'/releases';
 return async c=>{
  if(prod()||!identity(c)||c.repository!==repository||!positive(c.releaseId)||!positive(c.assetId)||
   !sha(c.encryptedSha256)||!Number.isSafeInteger(c.bytes)||c.bytes<4||c.bytes>MAX_ARCHIVE_BYTES||
   c.assetName!==name(c))refuse();
  // GitHub's release membership endpoint binds the asset to the exact release.
  const signal=AbortSignal.timeout(25000);
  let member;
  for(let page=1;page<=10;page++){
   const response=await fetchImpl(base+'/'+c.releaseId+'/assets?per_page=100&page='+page,{
    headers:{Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'},redirect:'manual',signal});
   if(response.status!==200||!response.body)refuse();
   let size=0;const parts=[];
   for await(const part of response.body){size+=part.byteLength;if(size>1024*1024)refuse();parts.push(Buffer.from(part))}
   const rows=JSON.parse(Buffer.concat(parts).toString('utf8'));
   if(!Array.isArray(rows)||rows.length>100)refuse();
   const matches=rows.filter(x=>x&&x.id===c.assetId);
   if(matches.length>1)refuse();
   if(matches.length){member=matches[0];break}
   if(rows.length<100)break;
  }
  if(!member||member.name!==c.assetName||member.state!=='uploaded'||
   member.size!==c.bytes+36||member.content_type!=='application/octet-stream'||
   member.digest!=='sha256:'+c.encryptedSha256)refuse();
  const resolve=createReleaseResolver({owner,repo,findRelease:async q=>identity(q)&&c.sku===q.sku&&c.version===q.version&&c.sha256===q.sha256?c:null,fetchImpl});
  const result=await resolve({sku:c.sku,version:c.version,sha256:c.sha256});
  try{
   if(prod())refuse();
   return {...c,state:'uploaded',encryptedBytes:c.bytes+36,observedEncryptedSha256:c.encryptedSha256,
    verifiedAt:now(),proofRef:'github-'+c.assetId+'-'+c.encryptedSha256};
  }finally{await result.dispose()}
 };
}
export function createTestReleaseRegistry({mode,db,owner,repo,verifyRemote,fetchImpl=fetch,now=sec}){
 if(mode!=='test'||prod()||!db||typeof db.query!=='function'||(verifyRemote!==undefined&&typeof verifyRemote!=='function')||typeof now!=='function'||
 typeof owner!=='string'||!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner)||
 typeof repo!=='string'||!/^[A-Za-z0-9_.-]{1,100}$/.test(repo)||repo==='.'||repo==='..')refuse();
 const repository=(owner+'/'+repo).toLowerCase();
 const verifier=verifyRemote??createGithubTestReleaseVerifier({owner,repo,fetchImpl,now});
 function clock(){if(prod())refuse();const n=now();if(!positive(n))refuse();return n;}
 async function findRelease(q){clock();return lookupRelease(db,repository,q);}
 async function registerVerifiedAsset(candidate){
  clock();if(!identity(candidate)||candidate.repository!==repository||!positive(candidate.releaseId)||!positive(candidate.assetId)||
    !sha(candidate.encryptedSha256)||!Number.isSafeInteger(candidate.bytes)||candidate.bytes<4||candidate.bytes>MAX_ARCHIVE_BYTES||
    candidate.assetName!==name(candidate))refuse();
  const c=Object.freeze({sku:candidate.sku,version:candidate.version,sha256:candidate.sha256,repository,
   releaseId:candidate.releaseId,assetId:candidate.assetId,assetName:candidate.assetName,encryptedSha256:candidate.encryptedSha256,bytes:candidate.bytes});
  // Refuse unknown/unqualified local release before requesting remote proof.
  const {rows:[local]}=await db.query('SELECT sku FROM flux_market.releases WHERE sku=$1 AND version=$2 AND sha256=$3 AND verified',[c.sku,c.version,c.sha256]);
  if(!local)refuse();
  const proof=await verifier(c),current=clock();
  if(!proof||!core(c,proof)||proof.state!=='uploaded'||proof.encryptedBytes!==c.bytes+36||
    proof.observedEncryptedSha256!==c.encryptedSha256||!ref(proof.proofRef)||
    !positive(proof.verifiedAt)||proof.verifiedAt>current||current-proof.verifiedAt>300)refuse();
  const {rows:[r]}=await db.query(`INSERT INTO flux_market.test_release_assets(sku,version,sha256,repository,release_id,asset_id,
    asset_name,encrypted_sha256,plaintext_bytes,proof_ref,verified_at)
    SELECT r.sku,r.version,r.sha256,$4,$5,$6,$7,$8,$9,$10,$11 FROM flux_market.releases r
    WHERE r.sku=$1 AND r.version=$2 AND r.sha256=$3 AND r.verified
    ON CONFLICT DO NOTHING RETURNING sku`,
   [c.sku,c.version,c.sha256,repository,c.releaseId,c.assetId,c.assetName,c.encryptedSha256,c.bytes,proof.proofRef,proof.verifiedAt]);
  if(r)return {status:'registered_test'};
  const previous=await findRelease(c);
  if(!previous||!core(previous,c))refuse();
  return {status:'already_registered_test'};
 }
 async function registerReceipt(r){
  clock();if(!r||r.schema!==1||r.paymentEnabled!==false||typeof r.owner!=='string'||typeof r.repo!=='string'||
   (r.owner+'/'+r.repo).toLowerCase()!==repository||!identity(r)||r.file!==name(r)||
   !Number.isSafeInteger(r.price_cents)||r.price_cents<=0||r.price_cents>2147483647||
   typeof r.currency!=='string'||!/^[a-z]{3}$/.test(r.currency))refuse();
  const {rows:[p]}=await db.query('SELECT price_cents,currency FROM flux_market.products WHERE sku=$1',[r.sku]);
  if(!p||p.price_cents!==r.price_cents||p.currency!==r.currency)refuse();
  return registerVerifiedAsset({sku:r.sku,version:r.version,sha256:r.sha256,repository,releaseId:r.releaseId,
   assetId:r.assetId,assetName:r.file,encryptedSha256:r.encryptedSha256,bytes:r.bytes});
 }
 return {findRelease,registerVerifiedAsset,registerReceipt};
}

