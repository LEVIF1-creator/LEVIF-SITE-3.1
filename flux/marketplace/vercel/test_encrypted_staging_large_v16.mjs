import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,randomBytes} from 'node:crypto';
import {mkdtemp,mkdir,rm,writeFile,readFile,unlink,open,readdir,symlink,stat} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createReadStream} from 'node:fs';
import {stageArchive} from './encrypted_staging_v13.mjs';
import {run} from './encrypted_cli_v14.mjs';
import {decryptArchive} from './encrypted_archive_v12.mjs';
import {decryptFileVerified,MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';

const hash=b=>createHash('sha256').update(b).digest('hex');
const M=1024*1024;
function fixtureZip(size){
 // A real uncompressed ZIP with one member, local+central records and EOCD.
 const filename=Buffer.from('fixture.bin'),data=Buffer.alloc(size,0x2a);
 let crc=0xffffffff;
 for(const byte of data){crc^=byte;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)}
 crc=(crc^0xffffffff)>>>0;
 const local=Buffer.alloc(30),central=Buffer.alloc(46),end=Buffer.alloc(22);
 local.writeUInt32LE(0x04034b50);local.writeUInt16LE(20,4);
 local.writeUInt32LE(crc,14);local.writeUInt32LE(size,18);local.writeUInt32LE(size,22);local.writeUInt16LE(filename.length,26);
 central.writeUInt32LE(0x02014b50);central.writeUInt16LE(20,4);central.writeUInt16LE(20,6);
 central.writeUInt32LE(crc,16);central.writeUInt32LE(size,20);central.writeUInt32LE(size,24);central.writeUInt16LE(filename.length,28);
 end.writeUInt32LE(0x06054b50);end.writeUInt16LE(1,8);end.writeUInt16LE(1,10);
 end.writeUInt32LE(central.length+filename.length,12);end.writeUInt32LE(local.length+filename.length+size,16);
 return Buffer.concat([local,filename,data,central,filename,end]);
}
const large=fixtureZip(5*M);
const small=fixtureZip(32);
async function fixture(fn,zip=large){
 const root=await mkdtemp(join(tmpdir(),'flux-stage-v16-test-'));
 try{
  const output=join(root,'staging'),checkout=join(root,'checkout'),source=join(root,'source.zip');
  await mkdir(output);await mkdir(checkout);await writeFile(source,zip);
  const sku='FIXTURE-TITAN',version='v16',master=randomBytes(32),expectedSha256=hash(zip);
  const args={source,output,checkout,sku,version,master,expectedSha256,resumeExact:true};
  const command=[source,output,checkout,sku,version,'--resume-exact',expectedSha256];
  const env={FLUX_ENCRYPTED_STAGING_ENABLED:'true',FLUX_ARCHIVE_MASTER_HEX:master.toString('hex')};
  await fn({args,command,env,output,root,zip});
 }finally{await rm(root,{recursive:true,force:true})}
}
const receiptPath=(output,r)=>join(output,r.file.replace(/\.fluxenc$/,'.json'));
async function contents(output,r,zip,master){
 const ciphertext=await readFile(join(output,r.file));
 assert.equal(ciphertext.length,zip.length+36);assert.equal(hash(ciphertext),r.encryptedSha256);
 assert.equal(r.bytes,ciphertext.length);assert.equal(r.paymentEnabled,false);assert.equal(r.sha256,hash(zip));
 const proof=await decryptFileVerified({source:join(output,r.file),master,sku:r.sku,version:r.version,sha256:r.sha256,bytes:zip.length});
 try{assert.deepEqual(await readFile(proof.path),zip)}finally{await proof.dispose()}
 assert.deepEqual((await readdir(output)).sort(),[r.file,r.file.replace(/\.fluxenc$/,'.json')].sort());
}
test('V14 CLI entry point supports large exact retry, old 5-arg semantics unchanged',()=>fixture(async({args,command,env,output,zip})=>{
 const r=await run(command,env);await contents(output,r,zip,args.master);
 const before=await stat(join(output,r.file));
 assert.deepEqual(await run(command,env),r);assert.equal((await stat(join(output,r.file))).mtimeMs,before.mtimeMs);
 await assert.rejects(run(command.slice(0,5),env),{code:'EEXIST'});
 await assert.rejects(run(command,{...env,FLUX_ENCRYPTED_STAGING_ENABLED:'false'}),/disabled/);
}));
test('V13/V14 small encrypted format still decrypts through V12 and V16',()=>fixture(async({args,command,env,output,zip})=>{
 const r=await run(command.slice(0,5),env);
 assert.deepEqual(decryptArchive(await readFile(join(output,r.file)),args.master,r.sku,r.version,r.sha256),zip);
 await contents(output,r,zip,args.master);assert.deepEqual(await stageArchive(args),r);
},small));
test('exact recovery after interrupted receipt, no replacement of established ciphertext',()=>fixture(async({args,output,zip})=>{
 const r=await stageArchive(args),object=join(output,r.file),before=await readFile(object);
 await unlink(receiptPath(output,r));const recovered=await stageArchive(args);
 assert.deepEqual(recovered,r);assert.deepEqual(await readFile(object),before);await contents(output,r,zip,args.master);
 await unlink(object);await assert.rejects(stageArchive(args),/Receipt without encrypted object/);
 assert.equal((await readdir(output)).length,1);
}));
test('tampered ciphertext, changed receipt and wrong key rejected without replacement',()=>fixture(async({args,output})=>{
 const r=await stageArchive(args),object=join(output,r.file);
 const original=await readFile(object),bad=Buffer.from(original);bad[30]^=1;
 await writeFile(object,bad);await assert.rejects(stageArchive(args));assert.deepEqual(await readFile(object),bad);
 await writeFile(object,original);await assert.rejects(stageArchive({...args,master:randomBytes(32)}));
 const receipt=receiptPath(output,r);await writeFile(receipt,JSON.stringify({...r,sku:'other'}));
 await assert.rejects(stageArchive(args),/Receipt mismatch/);assert.equal(JSON.parse(await readFile(receipt,'utf8')).sku,'other');
}));
test('source mismatch, undersized, oversized and source symlink never install a receipt',()=>fixture(async({args,root,output})=>{
 await assert.rejects(stageArchive({...args,expectedSha256:'0'.repeat(64)}),/Source hash mismatch/);
 const tooLarge=join(root,'over.zip'),fd=await open(tooLarge,'wx');try{await fd.truncate(MAX_ARCHIVE_BYTES+1)}finally{await fd.close()}
 await assert.rejects(stageArchive({...args,source:tooLarge}),/oversized/);
 const tiny=join(root,'tiny.zip');await writeFile(tiny,Buffer.alloc(3));await assert.rejects(stageArchive({...args,source:tiny}),/oversized/);
 const link=join(root,'source-link.zip');
 try{await symlink(args.source,link,'file');await assert.rejects(stageArchive({...args,source:link}),/Unsafe source/)}
 catch(e){if(!['EPERM','EACCES','ENOTSUP'].includes(e.code))throw e}
 assert.deepEqual(await readdir(output),[]);
}));
test('exact concurrent writers share one immutable installation and receipt',()=>fixture(async({args,output,zip})=>{
 const receipts=await Promise.all([stageArchive(args),stageArchive(args)]);
 assert.deepEqual(receipts[0],receipts[1]);await contents(output,receipts[0],zip,args.master);
}));
