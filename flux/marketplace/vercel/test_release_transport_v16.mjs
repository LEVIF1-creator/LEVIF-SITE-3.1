import test from 'node:test';
import assert from 'node:assert/strict';
import {randomBytes,createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {encryptFileVerified} from './verified_transport_v16.mjs';
import {createReleaseResolver} from './release_transport_v16.mjs';
import {resolve} from 'node:path';
const zipPath=process.env.FLUX_V16_TEST_ARCHIVE?resolve(process.env.FLUX_V16_TEST_ARCHIVE):fileURLToPath(new URL('../../telechargements/packs/FLUX-HORIZON-STOCK-V1.zip',import.meta.url));
const zip=await readFile(zipPath),hash=b=>createHash('sha256').update(b).digest('hex');
const query={sku:'FLUX-HORIZON-STOCK-V1',version:'v1',sha256:hash(zip)};
assert.equal(query.sha256,'f97c4500979eb516345d19ebcd77e7c6fd92778e20acca011a2e94edc65ebc68');
const master=randomBytes(32);
async function run(fn){
 const enc=await encryptFileVerified({...query,source:zipPath,master});
 try{
  const blob=await readFile(enc.path),r={...query,assetId:321,bytes:zip.length,encryptedSha256:enc.encryptedSha256};
  const api='https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/releases/assets/321';
  const cdn='https://release-assets.githubusercontent.com/immutable-fixture';
  const make=(opts={})=>{
   const calls=[];
   const fetchImpl=async(url,input)=>{
    calls.push({url,input});
    if(url===api&&input?.headers?.Accept==='application/vnd.github+json')return Response.json({id:321,state:'uploaded',size:blob.length,digest:'sha256:'+r.encryptedSha256,...opts.meta});
    if(url===api)return opts.direct?new Response(opts.body??blob):new Response(null,{status:opts.status??302,headers:{location:opts.redirect??cdn}});
    if(url===cdn)return new Response(opts.body??blob);
    throw Error('unexpected network URL');
   };
   const resolve=createReleaseResolver({owner:'LEVIF1-creator',repo:'LEVIF-SITE-3.1',findRelease:async()=>({...r,...opts.registry}),fetchImpl});
   return {resolve,calls};
  };
  await fn({blob,make});
 }finally{await enc.dispose()}
}
test('exact encrypted historical asset via bounded public redirect',()=>run(async({blob,make})=>{
 const {resolve,calls}=make();const obj=await resolve(query);try{assert.deepEqual(await readFile(obj.path),blob);assert.equal(calls.length,3);assert.equal(calls[2].input.headers,undefined)}finally{await obj.dispose()}
}));
test('direct 200 response works',()=>run(async({blob,make})=>{const obj=await make({direct:true}).resolve(query);try{assert.deepEqual(await readFile(obj.path),blob)}finally{await obj.dispose()}}));
test('registry, asset metadata, state mismatches rejected before download',()=>run(async({make})=>{
 for(const opts of [{registry:{sku:'OTHER'}},{meta:{size:4}},{meta:{digest:'sha256:'+'f'.repeat(64)}},{meta:{state:'starter'}}]){
  const {resolve,calls}=make(opts);await assert.rejects(resolve(query));assert.ok(calls.length<=1)}
}));
test('untrusted redirect and rate limit not followed',()=>run(async({make})=>{
 for(const opts of [{redirect:'https://example.invalid/stolen'},{redirect:'http://release-assets.githubusercontent.com/fixture'},{status:429}]){
 const {resolve,calls}=make(opts);await assert.rejects(resolve(query));assert.equal(calls.length,2)}
}));
test('truncated, extended, changed ciphertext all refused',()=>run(async({blob,make})=>{
 const tampered=Buffer.from(blob);tampered[15]^=1;
 for(const body of [blob.subarray(0,-1),Buffer.concat([blob,Buffer.from([1])]),tampered])await assert.rejects(make({body}).resolve(query))
}));
