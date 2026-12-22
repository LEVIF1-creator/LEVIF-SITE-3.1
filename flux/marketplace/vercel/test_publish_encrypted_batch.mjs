import test from 'node:test';
import assert from 'node:assert/strict';
import {randomBytes,createHash} from 'node:crypto';
import {readFile,mkdtemp,copyFile,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {encryptFileVerified} from './verified_transport_v16.mjs';
import {publishEncryptedBatch} from './release_transport_v16.mjs';
import {resolve} from 'node:path';
const zipPath=process.env.FLUX_V16_TEST_ARCHIVE?resolve(process.env.FLUX_V16_TEST_ARCHIVE):fileURLToPath(new URL('../../telechargements/packs/FLUX-HORIZON-STOCK-V1.zip',import.meta.url));
const zip=await readFile(zipPath),hash=b=>createHash('sha256').update(b).digest('hex');
const query={sku:'FLUX-HORIZON-STOCK-V1',version:'v1',sha256:hash(zip)};
assert.equal(query.sha256,'f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68');
const master=randomBytes(32);
async function run(fn){
 const dir=await mkdtemp(join(tmpdir(),'flux-upload-test-'));
 const enc=await encryptFileVerified({...query,source:zipPath,master});
 try{
  const file=hash(Buffer.from(JSON.stringify([query.sku,query.version,query.sha256])))+'.fluxenc',path=join(dir,file);
  await copyFile(enc.path,path);
  const review={...query,evidence_ref:'fixture-reviewed-only',runtime_test:true,business_review:true,privacy_review:true,license_review:true,documentation_review:true,cloud_transfer_authorized:true,ip_disclosure_review:true};
  const receipt={...query,format:'FLUXENC1',encryptedSha256:enc.encryptedSha256,bytes:enc.bytes,file,paymentEnabled:false};
  const c={path,stagingRoot:dir,review,receipt};
  const seen=new Map();let calls=0;
  const remote={async listAssets(){calls++;return [...seen.values()]},async uploadEncrypted({name,size,encryptedSha256,openStream}){calls++;let chunks=[];for await(const b of openStream())chunks.push(b);
   const asset={id:77,name,size,digest:hash(Buffer.concat(chunks))};assert.equal(asset.digest,encryptedSha256);seen.set(name,asset);return asset;},
   async verifyAsset({name,sha256}){calls++;return seen.get(name)?.digest===sha256}};
  await fn({c,remote,seen,calls:()=>calls});
 }finally{await enc.dispose();await rm(dir,{recursive:true,force:true})}
}
const args=(c,remote)=>({candidates:[c],releaseId:9,master,remote});
test('preview reads and authenticates but never calls remote',()=>run(async({c,remote,calls})=>{
 assert.equal((await publishEncryptedBatch(args(c,remote))).selected,1);assert.equal(calls(),0);
}));
test('fake upload once, subsequent exact asset reused and reverified',()=>run(async({c,remote,calls})=>{
 const opts={...args(c,remote),apply:true};
 const one=await publishEncryptedBatch(opts),two=await publishEncryptedBatch(opts);
 assert.equal(one.verified[0].reused,false);assert.equal(two.verified[0].reused,true);assert.equal(calls(),5);
}));
test('missing review or tampered object fails before any remote call',()=>run(async({c,remote,calls})=>{
 c.review.license_review=false;await assert.rejects(publishEncryptedBatch({...args(c,remote),apply:true}));c.review.license_review=true;
 const b=await readFile(c.path);b[25]^=1;await writeFile(c.path,b);await assert.rejects(publishEncryptedBatch({...args(c,remote),apply:true}));assert.equal(calls(),0)
}));
test('no replacing a conflicting remote asset; no writes beyond release limit',()=>run(async({c,remote,seen,calls})=>{
 seen.set(c.receipt.file,{id:5,name:c.receipt.file,size:1,digest:'wrong'});await assert.rejects(publishEncryptedBatch({...args(c,remote),apply:true}));assert.equal(calls(),1);
 seen.clear();for(let i=0;i<1000;i++)seen.set('old'+i,{id:i+1,name:'old'+i,size:1});
 assert.deepEqual((await publishEncryptedBatch({...args(c,remote),apply:true})).verified,[]);
}));
test('batch byte budget gates writes; duplicate IDs refused',()=>run(async({c,remote,calls})=>{
 assert.equal((await publishEncryptedBatch({...args(c,remote),maxBytes:1})).selected,0);
 await assert.rejects(publishEncryptedBatch({...args(c,remote),candidates:[c,c]}));assert.equal(calls(),0);
}));
test('source replaced after listing: writes only authenticated private snapshot',()=>run(async({c,remote})=>{
 const oldList=remote.listAssets;
 remote.listAssets=async()=>{const assets=await oldList();await copyFile(zipPath,c.path);return assets};
 const result=await publishEncryptedBatch({...args(c,remote),apply:true});
 assert.equal(result.verified.length,1);
}));
