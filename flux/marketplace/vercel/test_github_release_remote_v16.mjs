import test from 'node:test';
import assert from 'node:assert/strict';
import {randomBytes,createHash} from 'node:crypto';
import {Readable} from 'node:stream';
import {mkdtemp,copyFile,rm,readFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createGithubReleaseRemote} from './github_release_remote_v16.mjs';
import {publishEncryptedBatch} from './release_transport_v16.mjs';
import {encryptFileVerified} from './verified_transport_v16.mjs';

const base='https://api.github.com/repos/example/flux/releases',release=base+'/9';
const upload='https://uploads.github.com/repos/example/flux/releases/9/assets';
const fakeToken='github_pat_FIXTURE_ONLY_123456789';
const hash=b=>createHash('sha256').update(b).digest('hex');
const name='a'.repeat(64)+'.fluxenc';
const bytes=Buffer.concat([Buffer.from('FLUXENC1'),Buffer.alloc(32,42)]);
const metadata=(id,name,body)=>({url:base+'/assets/'+id,id,name,size:body.length,content_type:'application/octet-stream',state:'uploaded',digest:'sha256:'+hash(body)});
const response=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{'content-type':'application/json'}});
function fixture({initial=[],releaseOverrides={},failPost=false,metaOverride={}}={}){
 let nextId=3000;const assets=new Map(initial.map(a=>[a.id,a])),calls=[];
 const fake=async(url,opts)=>{
  calls.push({url,method:opts.method});
  assert.equal(opts.redirect,'error');assert.equal(opts.headers.Authorization,'Bearer '+fakeToken);
  assert.ok(opts.signal instanceof AbortSignal);
  if(url===release)return response({id:9,url:release,assets_url:release+'/assets',upload_url:upload+'{?name,label}',draft:false,published_at:'2026-01-01T00:00:00Z',immutable:false,...releaseOverrides});
  if(url.startsWith(release+'/assets?per_page=100&page=')){
   const page=Number(url.split('=').at(-1));return response([...assets.values()].slice((page-1)*100,page*100));
  }
  if(url.startsWith(upload+'?name=')){
   assert.equal(opts.method,'POST');assert.equal(opts.headers['Content-Type'],'application/octet-stream');assert.equal(Number(opts.headers['Content-Length']),opts.body.length);
   const name=decodeURIComponent(url.split('=').at(-1));const a=metadata(nextId++,name,opts.body);assets.set(a.id,a);
   if(failPost)throw Error('uncertain');return response(a,201);
  }
  if(url.startsWith(base+'/assets/'))return response({...assets.get(Number(url.split('/').at(-1))),...metaOverride});
  throw Error('unexpected URL');
 };
 return {remote:(allowWrite=true)=>createGithubReleaseRemote({owner:'example',repo:'flux',releaseId:9,token:fakeToken,allowWrite,fetchImpl:fake}),assets,calls};
}
const candidate=(override={})=>({releaseId:9,name,size:bytes.length,encryptedSha256:hash(bytes),openStream:()=>Readable.from([bytes]),...override});
const verify=(id=3000)=>({releaseId:9,assetId:id,name,size:bytes.length,sha256:hash(bytes)});
test('adapter inert until opted in and correctly listed',async()=>{
 const f=fixture(),disabled=f.remote(false);assert.equal(f.calls.length,0);
 await disabled.listAssets(9);await assert.rejects(disabled.uploadEncrypted(candidate()));
 const enabled=f.remote();await assert.rejects(enabled.uploadEncrypted(candidate()));assert.equal(f.calls.filter(c=>c.method==='POST').length,0);
});
test('bounded pagination and identity verification',async()=>{
 const initial=Array.from({length:101},(_,i)=>metadata(i+1,'old-'+i,bytes));const f=fixture({initial});const remote=f.remote();
 assert.equal((await remote.listAssets(9)).length,101);
 assert.equal(f.calls.length,3);await assert.rejects(remote.verifyAsset(verify(1)));await assert.rejects(remote.listAssets(8));
 const a=await remote.uploadEncrypted(candidate());assert.equal(a.id,3000);assert.equal(await remote.verifyAsset(verify()),true);
 assert.equal((await remote.listAssets(9)).length,102);await assert.rejects(remote.uploadEncrypted(candidate()));
});
test('wrong upload host/release, draft and immutable release are fail-closed',async()=>{
 for(const releaseOverrides of [{upload_url:'https://evil.invalid/assets{?name,label}'},{upload_url:upload+'/../assets{?name,label}'},{id:8},{draft:true},{published_at:null}]){
  const f=fixture({releaseOverrides});await assert.rejects(f.remote().listAssets(9));assert.equal(f.calls.length,1);
 }
 const f=fixture({releaseOverrides:{immutable:true}});const r=f.remote();await r.listAssets(9);await assert.rejects(r.uploadEncrypted(candidate()));
});
test('no POST when plaintext, truncated input, mismatched digest or unsafe file name',async()=>{
 for(const overrides of [{name:'x.zip'},{encryptedSha256:'b'.repeat(64)},{size:41},{openStream:()=>Readable.from([Buffer.alloc(40)])}]){
   const f=fixture();const r=f.remote();await r.listAssets(9);await assert.rejects(r.uploadEncrypted(candidate(overrides)));assert.equal(f.calls.filter(c=>c.method==='POST').length,0);
 }
});
test('uncertain upload stops writes; re-list confirms existing rather than replacing',async()=>{
 const f=fixture({failPost:true});const r=f.remote();await r.listAssets(9);
 await assert.rejects(r.uploadEncrypted(candidate()));await assert.rejects(r.uploadEncrypted(candidate()));assert.equal(f.calls.filter(c=>c.method==='POST').length,1);
 assert.equal((await r.listAssets(9))[0].id,3000);assert.equal(await r.verifyAsset(verify()),true);
});
test('remote metadata must include exact digest, case, length and state',async()=>{
 for(const metaOverride of [{digest:null},{name:name.toUpperCase()},{size:41},{state:'starter'},{content_type:'application/zip'}]){
  const f=fixture({metaOverride});const r=f.remote();await r.listAssets(9);await r.uploadEncrypted(candidate());await assert.rejects(r.verifyAsset(verify()));
 }
});
test('more than 1000 assets and duplicate remote names rejected',async()=>{
 for(const initial of [Array.from({length:1001},(_,i)=>metadata(i+1,'old-'+i,bytes)),[metadata(1,'same',bytes),metadata(2,'same',bytes)]]){
  const f=fixture({initial});await assert.rejects(f.remote().listAssets(9));assert.ok(f.calls.length<=12);
 }
});
test('redirect responses cannot be followed even if mock ignores redirect option',async()=>{
 let calls=0;const r=createGithubReleaseRemote({owner:'example',repo:'flux',releaseId:9,token:fakeToken,fetchImpl:async()=>{calls++;return new Response(null,{status:302,headers:{location:'https://evil.invalid/'}})}});
 await assert.rejects(r.listAssets(9));assert.equal(calls,1);
});
test('existing publishEncryptedBatch entry point verifies and reuses exact ciphertext (simulated GitHub)',async()=>{
 const source=process.env.FLUX_V16_TEST_ARCHIVE?resolve(process.env.FLUX_V16_TEST_ARCHIVE):fileURLToPath(new URL('../../telechargements/packs/FLUX-HORIZON-STOCK-V1.zip',import.meta.url));
 const sha256=hash(await readFile(source));assert.equal(sha256,'f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68');
 const identity={sku:'FLUX-HORIZON-STOCK-V1',version:'v1',sha256},master=randomBytes(32);
 const dir=await mkdtemp(join(tmpdir(),'flux-remote-fixture-'));let enc;
 try{
  enc=await encryptFileVerified({...identity,source,master});
  const file=hash(Buffer.from(JSON.stringify([identity.sku,identity.version,sha256])))+'.fluxenc',path=join(dir,file);
  await copyFile(enc.path,path);
  const review={...identity,evidence_ref:'fixture-reviewed-only',runtime_test:true,business_review:true,privacy_review:true,license_review:true,documentation_review:true,cloud_transfer_authorized:true,ip_disclosure_review:true};
  const receipt={...identity,format:'FLUXENC1',encryptedSha256:enc.encryptedSha256,bytes:enc.bytes,file,paymentEnabled:false};
  const f=fixture(),remote=f.remote(),args={candidates:[{path,stagingRoot:dir,review,receipt}],releaseId:9,master,remote};
  assert.equal((await publishEncryptedBatch(args)).status,'preview');assert.equal(f.calls.length,0);
  assert.equal((await publishEncryptedBatch({...args,apply:true})).verified[0].reused,false);
  assert.equal((await publishEncryptedBatch({...args,apply:true})).verified[0].reused,true);
  assert.equal(f.calls.filter(c=>c.method==='POST').length,1);
 }finally{await enc?.dispose();await rm(dir,{recursive:true,force:true})}
});
