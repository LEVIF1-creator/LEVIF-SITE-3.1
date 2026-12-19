import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {Readable} from 'node:stream';
import {transferOne,selectBatch,credentials,verifyStored} from './transfer_blobs.mjs';
import * as sdk from '@vercel/blob';
const bytes=Buffer.from('synthetic archive fixture');
const digest=createHash('sha256').update(bytes).digest('hex');
const item={sha256:digest,object_key:'objects/'+digest+'.zip',status:'ready',bytes:bytes.length};
const key='flux-titan/'+item.object_key,store='fixture123',token='fixture';
function fake(initial=null){
  let data=initial,puts=0;
  const meta={pathname:key,url:'https://'+store+'.private.blob.vercel-storage.com/'+key};
  return {get puts(){return puts;},async get(k,o){assert.equal(k,key);assert.equal(o.access,'private');assert.equal(o.useCache,false);return data===null?null:{statusCode:200,blob:meta,stream:Readable.from([data])};},async put(k,b,o){assert.equal(k,key);assert.equal(o.access,'private');assert.equal(o.allowOverwrite,false);assert.equal(o.addRandomSuffix,false);puts++;if(data!==null)throw Error('exists');data=b;return meta;}};
}
test('SDK supports private get and put',()=>{assert.equal(typeof sdk.get,'function');assert.equal(typeof sdk.put,'function');});
test('upload once, read-back hash, retry without duplicate',async()=>{
  const b=fake();assert.equal(await transferOne(item,bytes,store,token,b),'uploaded_verified');
  assert.equal(await transferOne(item,bytes,store,token,b),'already_verified');assert.equal(b.puts,1);
});
test('reject changed archive and remote conflicts without overwrite',async()=>{
  const b=fake(Buffer.from('different'));
  await assert.rejects(transferOne(item,bytes,store,token,b));assert.equal(b.puts,0);
  await assert.rejects(transferOne(item,Buffer.from('changed'),store,token,b));assert.equal(b.puts,0);
});
test('reject public or wrong store response',async()=>{
  const b=fake(bytes);const get=b.get;
  b.get=async(...a)=>{const r=await get(...a);r.blob.url='https://public.blob.vercel-storage.com/'+key;return r;};
  await assert.rejects(transferOne(item,bytes,store,token,b));assert.equal(b.puts,0);
});
test('deduplicate, bound batch and require dedicated token',()=>{
  assert.equal(selectBatch([item,item],new Set(),10,100).length,1);
  assert.equal(selectBatch([item],new Set([digest]),10,100).length,0);
  assert.equal(selectBatch([item],new Set(),10,1).length,0);
  assert.throws(()=>credentials({FLUX_BLOB_STORE_ID:store,FLUX_BLOB_TRANSFER_TOKEN:'vercel_blob_rw_other_secret'}));
  assert.equal(credentials({FLUX_BLOB_STORE_ID:'store_'+store,FLUX_BLOB_TRANSFER_TOKEN:'vercel_blob_rw_'+store+'_fixture'}).store,store);
});

test('verify remote without upload for release registration',async()=>{const b=fake(bytes);assert.equal(await verifyStored(item,store,token,b),key);assert.equal(b.puts,0);const missing=fake();await assert.rejects(verifyStored(item,store,token,missing));assert.equal(missing.puts,0);});
