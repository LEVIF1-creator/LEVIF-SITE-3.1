import {createCipheriv, createDecipheriv, createHash, hkdfSync, randomBytes} from 'node:crypto';
import {createReadStream, createWriteStream} from 'node:fs';
import {mkdtemp, open, rm, stat} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pipeline} from 'node:stream/promises';
import {Transform} from 'node:stream';

// Format exact FLUXENC1 V12. Authentication and hash verification finish
// BEFORE any plaintext is available to a response writer.
const MAGIC=Buffer.from('FLUXENC1');
export const MAX_ARCHIVE_BYTES=64*1024*1024;
const OVERHEAD=36;
const BLOCK=256*1024;
const digest=()=>createHash('sha256');
function identity(sku,version,hash){
 if(typeof sku!=='string'||typeof version!=='string'||typeof hash!=='string'||!/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(sku)||!/^[A-Za-z0-9_.-]{1,64}$/.test(version)||!/^[a-f0-9]{64}$/.test(hash))throw Error('Invalid identity');
 return Buffer.from(JSON.stringify([sku,version,hash]));
}
function key(master,aad){
 if(!Buffer.isBuffer(master)||master.length!==32)throw Error('32-byte master required');
 return Buffer.from(hkdfSync('sha256',master,Buffer.from('FLUX-archive-v1'),aad,32));
}
function limit(n,max=MAX_ARCHIVE_BYTES){
 if(!Number.isSafeInteger(n)||n<4||n>max)throw Error('Archive size outside transport allowance');
}
function countHash(max){
 let count=0; const hash=digest();
 const stream=new Transform({transform(chunk,_,cb){count+=chunk.length;if(count>max)return cb(Error('Archive exceeds allowance'));hash.update(chunk);cb(null,chunk)}});
 return {stream,finish:()=>({bytes:count,sha256:hash.digest('hex')})};
}
async function privateDir(){return mkdtemp(join(tmpdir(),'flux-verified-'));}
// Output never touches caller's directory: isolated temporary artifact, cleanup mandatory.
export async function encryptFileVerified({source,master,sku,version,sha256}){
 const aad=identity(sku,version,sha256);const k=key(master,aad);
 const dir=await privateDir();const path=join(dir,'archive.fluxenc');
 try{
  const input=await stat(source);if(!input.isFile())throw Error('Not a regular file');limit(input.size);
  const nonce=randomBytes(12);const header=Buffer.concat([MAGIC,nonce]);
  const cipher=createCipheriv('aes-256-gcm',k,nonce);cipher.setAAD(aad);
  const handle=await open(path,'wx',0o600);try{await handle.writeFile(header)}finally{await handle.close()}
  const counter=countHash(MAX_ARCHIVE_BYTES);
  // One pass over source. A source change causes a hash mismatch, no artifact returned.
  await pipeline(createReadStream(source,{highWaterMark:BLOCK}),counter.stream,cipher,createWriteStream(path,{flags:'a',mode:0o600}));
  const observed=counter.finish();if(observed.sha256!==sha256||observed.bytes!==input.size)throw Error('Source hash/length mismatch');
  const end=await open(path,'a');try{await end.writeFile(cipher.getAuthTag())}finally{await end.close()}
  // Re-read and authenticate the exact encrypted bytes before staging.
  const verified=await decryptFileVerified({source:path,master,sku,version,sha256,bytes:observed.bytes});
  try { const h=digest();for await(const chunk of createReadStream(path,{highWaterMark:BLOCK}))h.update(chunk);
   return {path,sha256,encryptedSha256:h.digest('hex'),bytes:observed.bytes+OVERHEAD,dispose:()=>rm(dir,{recursive:true,force:true})};
  }finally{await verified.dispose()}
 }catch(e){await rm(dir,{recursive:true,force:true});throw e}finally{k.fill(0)}
}
// The caller must enforce a server-side purchase entitlement before calling.
// No decrypted path is returned if input/tag/hash/size failed. The caller must
// stream the returned verified file, dispose once transfer completes or aborts.
export async function decryptFileVerified({source,master,sku,version,sha256,bytes}){
 const aad=identity(sku,version,sha256);const k=key(master,aad);limit(bytes);
 const dir=await privateDir();const path=join(dir,'archive.zip');let handle;
 try{
  handle=await open(source,'r');const st=await handle.stat();
  if(!st.isFile()||st.size!==bytes+OVERHEAD)throw Error('Encrypted size mismatch');
  const header=Buffer.alloc(20),tag=Buffer.alloc(16);
  if((await handle.read(header,0,20,0)).bytesRead!==20||!header.subarray(0,8).equals(MAGIC))throw Error('Invalid header');
  if((await handle.read(tag,0,16,st.size-16)).bytesRead!==16)throw Error('Invalid tag');
  const decipher=createDecipheriv('aes-256-gcm',k,header.subarray(8));decipher.setAAD(aad);decipher.setAuthTag(tag);
  const counter=countHash(bytes);
  // A file in a 0700 temp directory is not accessible to a network client.
  await pipeline(handle.createReadStream({start:20,end:st.size-17,highWaterMark:BLOCK,autoClose:false}),decipher,counter.stream,createWriteStream(path,{flags:'wx',mode:0o600}));
  const observed=counter.finish();if(observed.bytes!==bytes||observed.sha256!==sha256)throw Error('Plaintext identity mismatch');
  const zipHeader=Buffer.alloc(4);const f=await open(path,'r');try{if((await f.read(zipHeader,0,4,0)).bytesRead!==4||zipHeader.readUInt32LE(0)!==0x04034b50)throw Error('Not a ZIP')}finally{await f.close()}
  return {path,bytes,sha256,dispose:()=>rm(dir,{recursive:true,force:true})};
 }catch(e){await rm(dir,{recursive:true,force:true});throw e}finally{await handle?.close();k.fill(0)}
}
