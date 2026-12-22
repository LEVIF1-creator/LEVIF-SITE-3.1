import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,mkdir,readFile,writeFile,rm,access,readdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash,randomBytes} from 'node:crypto';
import {stageArchive} from './encrypted_staging_v13.mjs';
import {runEncryptedRelease} from './publish_encrypted_cli_v16.mjs';

const hash=b=>createHash('sha256').update(b).digest('hex');
const zipPath=process.env.FLUX_V16_TEST_ARCHIVE?resolve(process.env.FLUX_V16_TEST_ARCHIVE):fileURLToPath(new URL('../../telechargements/packs/FLUX-HORIZON-STOCK-V1.zip',import.meta.url));
const zip=await readFile(zipPath),sha256=hash(zip);
assert.equal(sha256,'f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68');
const sku='FLUX-HORIZON-STOCK-V1',version='v1';
const base='https://api.github.com/repos/example/flux/releases',release=base+'/9',upload='https://uploads.github.com/repos/example/flux/releases/9/assets';
const fakeToken='github_pat_FIXTURE_ONLY_123456789';
const response=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:{'content-type':'application/json'}});
function http(){
 const assets=new Map(),calls=[];let fail=false;
 const fetchImpl=async(url,o)=>{
  calls.push({url,method:o.method});assert.equal(o.redirect,'error');assert.equal(o.headers.Authorization,'Bearer '+fakeToken);
  if(url===release)return response({id:9,url:release,assets_url:release+'/assets',upload_url:upload+'{?name,label}',draft:false,published_at:'2026-01-01T00:00:00Z'});
  if(url===release+'/assets?per_page=100&page=1')return response([...assets.values()]);
  if(url.startsWith(upload+'?name=')){
   const name=decodeURIComponent(url.split('=').at(-1)),id=100+assets.size;
   assert.equal(o.body.subarray(0,8).toString('ascii'),'FLUXENC1');
   const a={id,name,content_type:'application/octet-stream',size:o.body.length,state:'uploaded',digest:'sha256:'+hash(o.body),url:base+'/assets/'+id};
   assets.set(id,a);if(fail)throw Error('uncertain');return response(a,201);
  }
  if(url.startsWith(base+'/assets/'))return response(assets.get(Number(url.split('/').at(-1))));
  throw Error('unexpected');
 };
 return {fetchImpl,calls,assets,setFail:v=>fail=v};
}
const json=(p,x)=>writeFile(p,JSON.stringify(x));
async function fixture(fn){
 const root=await mkdtemp(join(tmpdir(),'flux-publish-cli-test-'));
 try{
  const state=join(root,'TITAN-DATA'),checkout=join(root,'checkout'),staging=join(state,'commerce-staging'),encrypted=join(staging,'encrypted');
  await mkdir(checkout);await mkdir(encrypted,{recursive:true});
  const source=join(root,'source.zip');await writeFile(source,zip);
  const master=randomBytes(32);
  const receipt=await stageArchive({source,output:encrypted,checkout,sku,version,master,expectedSha256:sha256,resumeExact:true});
  const manifest={schema:1,commercial_release:false,payment_activation:false,items:[{sku,sha256,object_key:'objects/'+sha256+'.zip',status:'staged_exact_zip',sale_enabled:false,commercial_review_required:true}]};
  const review={sku,version,sha256,price_cents:3900,currency:'eur',runtime_test:true,business_review:true,privacy_review:true,license_review:true,documentation_review:true,evidence_ref:'fixture-reviewed-only'};
  const approval={sku,sha256,cloud_transfer_authorized:true,privacy_review:true,ip_disclosure_review:true};
  const reviewPath=join(state,'blob-release-reviews.json'),approvalPath=join(state,'blob-transfer-approvals.json');
  await json(join(staging,'delivery-staging.json'),manifest);
  await json(reviewPath,{schema:1,items:[review]});await json(approvalPath,{schema:1,items:[approval]});
  const registry=join(staging,'encrypted-release-registry'),env={FLUX_GITHUB_RELEASE_OWNER:'example',FLUX_GITHUB_RELEASE_REPO:'flux',FLUX_GITHUB_RELEASE_ID:'9',FLUX_ARCHIVE_MASTER_HEX:master.toString('hex'),FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED:'true',FLUX_GITHUB_RELEASE_TOKEN:fakeToken};
  const httpFixture=http(),run=(apply=false,e=env)=>runEncryptedRelease(apply?[state,'--apply']:[state],e,{fetchImpl:httpFixture.fetchImpl});
  await fn({run,env,registry,receipt,review,approval,reviewPath,approvalPath,...httpFixture});
 }finally{await rm(root,{recursive:true,force:true})}
}
test('preview authenticates exact receipt without token, network or registry write',()=>fixture(async({run,env,calls,registry})=>{
 const r=await run(false,{...env,FLUX_GITHUB_RELEASE_TOKEN:undefined});assert.equal(r.status,'preview');assert.equal(r.selected,1);assert.equal(r.verified,0);assert.equal(calls.length,0);await assert.rejects(access(registry));
}));
test('apply requires explicit flag and exact independent commercial and transfer review',()=>fixture(async({run,env,calls,review,approval,reviewPath,approvalPath})=>{
 await assert.rejects(run(true,{...env,FLUX_GITHUB_ENCRYPTED_RELEASE_ENABLED:'false'}));assert.equal(calls.length,0);
 await json(approvalPath,{schema:1,items:[{...approval,cloud_transfer_authorized:'true'}]});
 assert.equal((await run(true)).counts.awaiting_transfer_approval,1);
 await json(approvalPath,{schema:1,items:[approval]});await json(reviewPath,{schema:1,items:[{...review,license_review:false}]});
 assert.equal((await run(true)).counts.awaiting_commercial_review,1);assert.equal(calls.length,0);
 await json(reviewPath,{schema:1,items:[review,review]});await assert.rejects(run(true));assert.equal(calls.length,0);
}));
test('apply stores immutable verified record, repeat skips registered candidate',()=>fixture(async({run,calls,registry,receipt,env})=>{
 const one=await run(true);assert.equal(one.uploaded,1);assert.equal(one.verified,1);assert.equal(one.catalogueChanged,false);
 const [file]=await readdir(registry);const p=join(registry,file),raw=await readFile(p,'utf8'),r=JSON.parse(raw);
 assert.equal(r.assetId,100);assert.equal(r.bytes,zip.length);assert.equal(r.encryptedSha256,receipt.encryptedSha256);assert.equal(r.price_cents,3900);assert.equal(r.paymentEnabled,false);
 assert.ok(!raw.includes(fakeToken)&&!raw.includes(env.FLUX_ARCHIVE_MASTER_HEX));
 const callsBefore=calls.length;assert.equal((await run(true)).counts.previously_registered,1);assert.equal(calls.length,callsBefore);assert.equal(await readFile(p,'utf8'),raw);
 await json(p,{...r,price_cents:1});await assert.rejects(run(true));assert.equal(calls.length,callsBefore);
}));
test('uncertain upload recovered by re-listing exact existing asset without second upload',()=>fixture(async({run,calls,registry,setFail})=>{
 setFail(true);await assert.rejects(run(true));await assert.rejects(access(registry));
 assert.equal(calls.filter(c=>c.method==='POST').length,1);setFail(false);
 const two=await run(true);assert.equal(two.verified,1);assert.equal(two.uploaded,0);assert.equal(calls.filter(c=>c.method==='POST').length,1);
 assert.equal((await readdir(registry)).length,1);
}));
