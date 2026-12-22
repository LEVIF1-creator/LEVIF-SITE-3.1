// Test-only adapter for V16 createReleaseResolver({owner,repo,findRelease}).
// Never publishes assets or activates offers. The verifier must independently
// retrieve trusted remote metadata AND hash the actual encrypted asset bytes.
import {createHash} from 'node:crypto';
import {MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
import {previewOrigin} from './preview_guard_v22.mjs';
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
export function createTestReleaseRegistry({mode,db,owner,repo,verifyRemote,now=sec}){
 if(mode!=='test'||prod()||!db||typeof db.query!=='function'||typeof verifyRemote!=='function'||typeof now!=='function'||
 typeof owner!=='string'||!/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner)||
 typeof repo!=='string'||!/^[A-Za-z0-9_.-]{1,100}$/.test(repo)||repo==='.'||repo==='..')refuse();
 const repository=(owner+'/'+repo).toLowerCase();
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
  const proof=await verifyRemote(c),current=clock();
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
 return {findRelease,registerVerifiedAsset};
}

