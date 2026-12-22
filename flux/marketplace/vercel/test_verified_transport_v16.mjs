import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,writeFile,stat,unlink,mkdtemp,rm} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash,randomBytes} from 'node:crypto';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createServer} from 'node:http';
import {once} from 'node:events';
import {pipeline} from 'node:stream/promises';
import {encryptArchive,decryptArchive} from './encrypted_archive_v12.mjs';
import {encryptFileVerified,decryptFileVerified,MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
const hash=b=>createHash('sha256').update(b).digest('hex');
const sku='FLUX-TEST-TRANSPORT',version='v1',master=randomBytes(32);
// Real ZIP structure with stored synthetic bytes: test exceeds 4.5 MB
// without committing a multi-megabyte binary fixture.
function storedZip(payload){
 const name=Buffer.from('fixture.bin');
 let crc=0xffffffff;
 for(const byte of payload){crc^=byte;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)}
 crc=(crc^0xffffffff)>>>0;
 const local=Buffer.alloc(30),central=Buffer.alloc(46),end=Buffer.alloc(22);
 local.writeUInt32LE(0x04034b50,0);local.writeUInt16LE(20,4);local.writeUInt32LE(crc,14);local.writeUInt32LE(payload.length,18);local.writeUInt32LE(payload.length,22);local.writeUInt16LE(name.length,26);
 central.writeUInt32LE(0x02014b50,0);central.writeUInt16LE(20,4);central.writeUInt16LE(20,6);central.writeUInt32LE(crc,16);central.writeUInt32LE(payload.length,20);central.writeUInt32LE(payload.length,24);central.writeUInt16LE(name.length,28);
 end.writeUInt32LE(0x06054b50,0);end.writeUInt16LE(1,8);end.writeUInt16LE(1,10);end.writeUInt32LE(central.length+name.length,12);end.writeUInt32LE(local.length+name.length+payload.length,16);
 return Buffer.concat([local,name,payload,central,name,end]);
}
const zip=storedZip(Buffer.alloc(6*1024*1024,65));
const sha256=hash(zip);
const small=Buffer.concat([Buffer.from([0x50,0x4b,3,4]),Buffer.from('test')]);
async function fixture(fn){
 const dir=await mkdtemp(join(tmpdir(),'flux-v16-test-'));
 try{const source=join(dir,'source.zip');await writeFile(source,zip);await fn({dir,source,sku,version,master,sha256,bytes:zip.length});}finally{await rm(dir,{recursive:true,force:true})}
}
test('more than four MiB round trip, exact authenticated bytes',()=>fixture(async a=>{
 const enc=await encryptFileVerified(a);try{const dec=await decryptFileVerified({...a,source:enc.path});
 try{assert.deepEqual(await readFile(dec.path),zip);assert.equal(hash(await readFile(enc.path)),enc.encryptedSha256)}finally{await dec.dispose()}}finally{await enc.dispose()}
}));
test('V12 existing envelope reads unchanged',()=>fixture(async a=>{
 const old=encryptArchive(small,master,sku,version);const p=join(a.dir,'old');await writeFile(p,old.encrypted);const v=await decryptFileVerified({...a,source:p,sha256:old.sha256,bytes:small.length});try{assert.deepEqual(await readFile(v.path),small)}finally{await v.dispose()}
}));
test('V16 small encrypted bytes readable by V12',()=>fixture(async a=>{
 await writeFile(a.source,small);const r=await encryptFileVerified({...a,sha256:hash(small)});try{assert.deepEqual(decryptArchive(await readFile(r.path),master,sku,version,hash(small)),small)}finally{await r.dispose()}
}));
test('wrong source SHA rejected',()=>fixture(a=>assert.rejects(encryptFileVerified({...a,sha256:'f'.repeat(64)}),/mismatch/)));
test('modified encrypted bytes, tag, wrong identity and truncated file rejected',()=>fixture(async a=>{
 const enc=await encryptFileVerified(a);try{const blob=await readFile(enc.path);for(const index of [0,20,blob.length-1]){
 const p=join(a.dir,'mut'+index),b=Buffer.from(blob);b[index]^=1;await writeFile(p,b);await assert.rejects(decryptFileVerified({...a,source:p}));}
 await assert.rejects(decryptFileVerified({...a,source:enc.path,sku:'OTHER'}));
 await assert.rejects(decryptFileVerified({...a,source:enc.path,version:'v2'}));
 await assert.rejects(decryptFileVerified({...a,source:enc.path,master:randomBytes(32)}));
 const p=join(a.dir,'truncated');await writeFile(p,blob.subarray(0,-1));await assert.rejects(decryptFileVerified({...a,source:p}));
 }finally{await enc.dispose()}
}));
test('rejects invalid limits before work',()=>fixture(a=>assert.rejects(decryptFileVerified({...a,bytes:MAX_ARCHIVE_BYTES+1}),/allowance/)));
test('HTTP local stream exceeds limit: no bytes without simulated entitlement, corrupt archive fails before response',()=>fixture(async a=>{
 const enc=await encryptFileVerified(a);let corrupt=false;
 const server=createServer(async(req,res)=>{
  if(req.headers.authorization!=='Bearer TEST-ENTITLEMENT'){res.writeHead(403).end();return}
  let verified;try{verified=await decryptFileVerified({...a,source:enc.path,sku:corrupt?'WRONG':sku});res.writeHead(200,{'Content-Type':'application/zip','Content-Length':String(verified.bytes),'Cache-Control':'private, no-store'});await pipeline(createReadStream(verified.path),res)}
  catch(e){if(!res.headersSent)res.writeHead(409).end();else res.destroy()}finally{await verified?.dispose()}
 });
 server.listen(0,'127.0.0.1');await once(server,'listening');const url='http://127.0.0.1:'+server.address().port;
 try{const unauth=await fetch(url);assert.equal(unauth.status,403);assert.equal((await unauth.arrayBuffer()).byteLength,0);
 const ok=await fetch(url,{headers:{authorization:'Bearer TEST-ENTITLEMENT'}});assert.equal(ok.status,200);assert.equal(hash(Buffer.from(await ok.arrayBuffer())),sha256);
 corrupt=true;const bad=await fetch(url,{headers:{authorization:'Bearer TEST-ENTITLEMENT'}});assert.equal(bad.status,409);assert.equal((await bad.arrayBuffer()).byteLength,0);
 }finally{await new Promise(r=>server.close(r));await enc.dispose()}
}));
