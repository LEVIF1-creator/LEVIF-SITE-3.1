import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,randomBytes} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {createTestReleaseRegistry} from './release_registry_v17.mjs';
import {createReleaseResolver} from './release_transport_v16.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');
const owner='LEVIF1-creator',repo='LEVIF-SITE-3.1',repository=(owner+'/'+repo).toLowerCase();
const sku='RELEASE-TEST',version='v1',sha256='a'.repeat(64),bytes=123,assetId=789,releaseId=123,encrypted=Buffer.alloc(bytes+36,23),encryptedSha256=hash(encrypted);
const assetName=hash(JSON.stringify([sku,version,sha256]))+'.fluxenc';
const candidate={sku,version,sha256,bytes,assetId,releaseId,encryptedSha256,repository,assetName};
const proof={...candidate,state:'uploaded',encryptedBytes:bytes+36,observedEncryptedSha256:encryptedSha256,verifiedAt:990,proofRef:'remote-readback-123'};
const lookup={sku,version,sha256};
function fixture(db){
 let fields={},calls=0;
 const options={db,owner,repo,mode:'test',now:()=>1000,verifyRemote:async q=>{calls++;return {...proof,...fields}}};
 return {registry:createTestReleaseRegistry(options),options,proof:v=>fields=v,calls:()=>calls};
}
function fakeDb(){
 let row,valid=true;
 return {unqualify:()=>valid=false,async query(sql,a){
  if(sql.startsWith('SELECT price_cents,currency FROM'))return {rows:a[0]===sku?[{price_cents:2900,currency:'eur'}]:[]};
  if(sql.startsWith('SELECT sku FROM'))return {rows:valid&&a[0]===sku&&a[1]===version&&a[2]===sha256?[{sku}]:[]};
  if(sql.startsWith('INSERT INTO')){if(!row&&valid){const [sku,version,sha256,repository,releaseId,assetId,assetName,encryptedSha256,bytes,proofRef,verifiedAt]=a;
   row={sku,version,sha256,repository,releaseId:String(releaseId),assetId:String(assetId),assetName,encryptedSha256,bytes,proofRef,verifiedAt:String(verifiedAt)};
   return {rows:[{sku}]}}return {rows:[]}}
  if(sql.startsWith('SELECT a.sku'))return {rows:valid&&row&&['sku','version','sha256','repository'].every((k,i)=>row[k]===a[i])?[row]:[]};
  throw Error('unexpected mocked SQL');
 }};
}
test('exact verified immutable mapping; duplicate idempotent and resolver lookup',async()=>{
 const f=fixture(fakeDb());assert.equal(await f.registry.findRelease(lookup),null);
 assert.equal((await f.registry.registerVerifiedAsset(candidate)).status,'registered_test');
 assert.equal((await f.registry.registerVerifiedAsset(candidate)).status,'already_registered_test');
 assert.deepEqual(await f.registry.findRelease(lookup),{...candidate,proofRef:proof.proofRef,verifiedAt:proof.verifiedAt});
 assert.equal(await f.registry.findRelease({...lookup,sha256:'f'.repeat(64)}),null);
});
test('remote proof required: exact asset bytes/digest/release/repo and time',async()=>{
 for(const bad of [{state:'new'},{assetId:1},{releaseId:1},{repository:'other/repo'},{observedEncryptedSha256:'c'.repeat(64)},{encryptedBytes:1},{verifiedAt:1},{proofRef:'https://example.invalid/token'}]){
  const f=fixture(fakeDb());f.proof(bad);await assert.rejects(f.registry.registerVerifiedAsset(candidate));assert.equal(await f.registry.findRelease(lookup),null);
 }
});
test('unqualified local release refused before remote call; later qualification withdrawal denies lookup',async()=>{
 const db=fakeDb(),f=fixture(db);await f.registry.registerVerifiedAsset(candidate);db.unqualify();
 assert.equal(await f.registry.findRelease(lookup),null);await assert.rejects(f.registry.registerVerifiedAsset(candidate));assert.equal(f.calls(),1);
});
test('conflicting id, plaintext size or ciphertext hash cannot replace immutable association',async()=>{
 const f=fixture(fakeDb());await f.registry.registerVerifiedAsset(candidate);
 for(const change of [{assetId:999},{bytes:124},{encryptedSha256:'c'.repeat(64)}]){
  const changed={...candidate,...change};f.proof({...changed,encryptedBytes:changed.bytes+36,observedEncryptedSha256:changed.encryptedSha256});
  await assert.rejects(f.registry.registerVerifiedAsset(changed));
 }assert.equal((await f.registry.findRelease(lookup)).assetId,assetId);
});
test('wrong repository, name, size and production refused',async()=>{
 const f=fixture(fakeDb());
 for(const altered of [{repository:'other/repo'},{assetName:'plain.zip'},{bytes:67108865},{assetId:NaN}]){
  await assert.rejects(f.registry.registerVerifiedAsset({...candidate,...altered}));
 }assert.equal(f.calls(),0);
 assert.throws(()=>createTestReleaseRegistry({...f.options,mode:'live'}));
});
test('actual V16 resolver reads exact encrypted fixture through registry, with mocked remote HTTP',async()=>{
 const f=fixture(fakeDb());await f.registry.registerVerifiedAsset(candidate);
 let calls=0;
 const resolveEncrypted=createReleaseResolver({owner,repo,findRelease:f.registry.findRelease,fetchImpl:async(url,request)=>{
  assert.ok(url.endsWith('/releases/assets/'+assetId));calls++;
  if(request.headers.Accept==='application/vnd.github+json')return new Response(JSON.stringify({id:assetId,state:'uploaded',size:bytes+36,digest:'sha256:'+encryptedSha256}));
  return new Response(encrypted,{headers:{'content-length':String(bytes+36)}});
 }});
 const r=await resolveEncrypted(lookup);try{assert.equal(hash(await readFile(r.path)),encryptedSha256);assert.equal(calls,2)}finally{await r.dispose()}
});
// The publication CLI's existing receipt reaches the registry with real readback
// logic and no injected proof provider. Only HTTP and DB are fixtures here.
const receipt={schema:1,owner,repo,releaseId,assetId,sku,version,sha256,encryptedSha256,bytes,file:assetName,price_cents:2900,currency:'eur',paymentEnabled:false};
function githubFixture({member={},payload=encrypted}={}){
 const calls=[];
 return {calls,fetchImpl:async(url,request)=>{
  assert.equal(request.headers.Authorization,undefined);assert.equal(request.method,undefined);
  calls.push(url);
  if(url.endsWith('/releases/'+releaseId+'/assets?per_page=100&page=1'))
   return new Response(JSON.stringify([{id:assetId,name:assetName,size:bytes+36,state:'uploaded',content_type:'application/octet-stream',digest:'sha256:'+encryptedSha256,...member}]));
  assert.ok(url.endsWith('/releases/assets/'+assetId));
  if(request.headers.Accept==='application/vnd.github+json')
   return new Response(JSON.stringify({id:assetId,state:'uploaded',size:bytes+36,digest:'sha256:'+encryptedSha256}));
  return new Response(payload,{headers:{'content-length':String(bytes+36)}});
 }};
}
test('publication receipt enters existing registry only after independent GitHub readback',async()=>{
 const f=githubFixture(),registry=createTestReleaseRegistry({mode:'test',db:fakeDb(),owner,repo,fetchImpl:f.fetchImpl,now:()=>1000});
 assert.equal((await registry.registerReceipt(receipt)).status,'registered_test');
 assert.equal((await registry.findRelease(lookup)).assetId,assetId);
 assert.equal(f.calls.length,3);
 assert.equal((await registry.registerReceipt(receipt)).status,'already_registered_test');
 assert.equal(f.calls.length,6);
});
test('receipt refuses wrong price, destination, payment flags and unqualified release without network',async()=>{
 const f=githubFixture(),db=fakeDb(),registry=createTestReleaseRegistry({mode:'test',db,owner,repo,fetchImpl:f.fetchImpl,now:()=>1000});
 for(const change of [{price_cents:1},{currency:'usd'},{repo:'wrong'},{paymentEnabled:true},{file:'plain.zip'},{sku:'unknown'}])
  await assert.rejects(registry.registerReceipt({...receipt,...change}));
 db.unqualify();await assert.rejects(registry.registerReceipt(receipt));
 assert.equal(f.calls.length,0);assert.equal(await registry.findRelease(lookup),null);
});
test('receipt refuses wrong release membership and corrupted remote bytes',async()=>{
 for(const bad of [{member:{id:1234}},{member:{name:'wrong.zip'}},{member:{digest:'sha256:'+'1'.repeat(64)}},{payload:Buffer.alloc(bytes+36,99)}]){
  const f=githubFixture(bad),registry=createTestReleaseRegistry({mode:'test',db:fakeDb(),owner,repo,fetchImpl:f.fetchImpl,now:()=>1000});
  await assert.rejects(registry.registerReceipt(receipt));
  assert.equal(await registry.findRelease(lookup),null);
 }
});
// Only configured dedicated test DB. Unique schema, never flux_market.
test('PostgreSQL real schema and registry constraints', {skip:!process.env.FLUX_TEST_DATABASE_URL},async()=>{
 const {default:pg}=await import('pg');const client=new pg.Client({connectionString:process.env.FLUX_TEST_DATABASE_URL,connectionTimeoutMillis:10000});
 const schema='flux_release_test_'+randomBytes(8).toString('hex');let created=false;
 const rewrite=x=>x.replaceAll('flux_market',schema);
 await client.connect();
 try{
  await client.query('CREATE SCHEMA '+schema);created=true;
  for(const n of ['schema.sql','release_registry_v17.sql'])await client.query(rewrite(await readFile(new URL(n,import.meta.url),'utf8')));
  await client.query(rewrite(`INSERT INTO flux_market.products VALUES('RELEASE-TEST','test','test','Python','test','test',100,'eur',true);
  INSERT INTO flux_market.releases VALUES('RELEASE-TEST','v1','test-object','${sha256}',true);
  INSERT INTO flux_market.products VALUES('RELEASE-TEST-2','test','test','Python','test','test',100,'eur',true);
  INSERT INTO flux_market.releases VALUES('RELEASE-TEST-2','v1','test-object-2','${sha256}',true);`));
  const db={query:(sql,args)=>client.query(rewrite(sql),args)};
  const f=fixture(db);assert.equal(await f.registry.findRelease(lookup),null);
  const http=githubFixture(),connected=createTestReleaseRegistry({mode:'test',db,owner,repo,fetchImpl:http.fetchImpl,now:()=>1000});
  assert.equal((await connected.registerReceipt({...receipt,price_cents:100})).status,'registered_test');
  assert.equal(http.calls.length,3);
  assert.equal((await f.registry.registerVerifiedAsset(candidate)).status,'already_registered_test');
  const other={...candidate,sku:'RELEASE-TEST-2',assetName:hash(JSON.stringify(['RELEASE-TEST-2',version,sha256]))+'.fluxenc'};
  f.proof({...other});await assert.rejects(f.registry.registerVerifiedAsset(other));
  assert.equal((await f.registry.findRelease(lookup)).assetId,assetId);
  await assert.rejects(client.query(rewrite("UPDATE flux_market.test_release_assets SET asset_id=987")));
  await assert.rejects(client.query(rewrite("DELETE FROM flux_market.test_release_assets")));
  await client.query(rewrite("UPDATE flux_market.releases SET verified=false WHERE sku='RELEASE-TEST'"));
  assert.equal(await f.registry.findRelease(lookup),null);
 }finally{
  try{if(created&&/^flux_release_test_[a-f0-9]{16}$/.test(schema)){await client.query('ROLLBACK');await client.query('DROP SCHEMA '+schema+' CASCADE')}}finally{await client.end()}
 }
});

