import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,readFile,copyFile,unlink,rm} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createHash} from 'node:crypto';
import {encryptArchive} from './encrypted_archive_v12.mjs';
import {encryptFileVerified} from './verified_transport_v16.mjs';
import {verify} from './verify_archive_key_v16.mjs';
const hash=b=>createHash('sha256').update(b).digest('hex');
const key=Buffer.alloc(32,0x42),wrong=Buffer.alloc(32,0x43);
const sku='FLUX-TEST-KEY-RECOVERY',version='v1';
async function fixture(dir,large){
 // This synthetic byte fixture models the transport format's ZIP-signature check.
 const plain=Buffer.alloc(large?(4*1024*1024+256):256,52);
 plain.writeUInt32LE(0x04034b50,0);
 const sha256=hash(plain),id=hash(Buffer.from(JSON.stringify([sku,version,sha256])));
 const name=id+'.fluxenc',object=join(dir,name),receipt=join(dir,id+'.json');
 let bytes,encryptedSha256;
 if(large){
  // Source belongs outside the encrypted archive inventory.
  const source=dir+'-fixture.zip';await writeFile(source,plain);
  try{
   const result=await encryptFileVerified({source,master:key,sku,version,sha256});
   try{await copyFile(result.path,object);bytes=result.bytes;encryptedSha256=result.encryptedSha256;}
   finally{await result.dispose();}
  }finally{await unlink(source);}
 }else{
  const result=encryptArchive(plain,key,sku,version);
  await writeFile(object,result.encrypted);bytes=result.encrypted.length;encryptedSha256=result.encryptedSha256;
 }
 await writeFile(receipt,JSON.stringify({format:'FLUXENC1',sku,version,sha256,encryptedSha256,bytes,file:name,paymentEnabled:false}));
 return {object,receipt,bytes};
}
for(const large of [false,true]){
 test(large?'proof >4MiB':'proof legacy V12',async()=>{
  const dir=await mkdtemp(join(tmpdir(),'flux-key-test-'));
  try{
   const f=await fixture(dir,large),before=hash(await readFile(f.object));
   assert.deepEqual(await verify(dir,key),{verified:true,count:1});
   await assert.rejects(verify(dir,wrong));
   assert.equal(hash(await readFile(f.object)),before);
   await unlink(f.receipt);await assert.rejects(verify(dir,key),/incomplete transaction/);
   assert.equal(hash(await readFile(f.object)),before);
  }finally{await rm(dir,{recursive:true,force:true});}
 });
}
