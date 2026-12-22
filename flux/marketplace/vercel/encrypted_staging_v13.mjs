import {readFile,mkdir,realpath,lstat,open,link,mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {constants,createWriteStream} from 'node:fs';
import {Transform} from 'node:stream';
import {pipeline} from 'node:stream/promises';
import {encryptFileVerified,decryptFileVerified,MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
import {resolve,relative,isAbsolute,join,sep} from 'node:path';
import {encryptArchive,decryptArchive} from './encrypted_archive_v12.mjs';
import {createHash} from 'node:crypto';
const MAX=4*1024*1024;
const digest=b=>createHash('sha256').update(b).digest('hex');
async function exists(p){
 try{return await lstat(p);}catch(e){if(e.code==='ENOENT')return null;throw e;}
}
async function boundedRead(p,max){
 const s=await lstat(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>max)throw Error('Unsafe or oversized object');
 const fd=await open(p,'r');
 try{
  const fresh=await fd.stat();
  if(!fresh.isFile()||fresh.dev!==s.dev||fresh.ino!==s.ino||fresh.size>max)throw Error('Object changed');
  const bytes=Buffer.alloc(fresh.size+1);
  let length=0;
  while(length<bytes.length){
   const {bytesRead}=await fd.read(bytes,length,bytes.length-length,null);
   if(!bytesRead)break;
   length+=bytesRead;
  }
  if(length!==fresh.size)throw Error('Object changed');
  return bytes.subarray(0,length);
 }finally{await fd.close();}
}
async function install(dest,path,bytes){
 const temp=await mkdtemp(join(dest,'.encrypt-tmp-'));
 try{
  const source=join(temp,'object');
  const fd=await open(source,'wx',0o600);
  try{await fd.writeFile(bytes);await fd.sync();}finally{await fd.close();}
  // Hard link is atomic and never replaces an existing name (including on NTFS).
  await link(source,path);
 }finally{await rm(temp,{recursive:true,force:true});}
}
// Large archive snapshots are bounded and private. Plaintext never enters the
// staging directory; only the authenticated ciphertext is installed in it.
// No cloud transfer; the local limit is separate from hosting limits.
function regular(s,max){
 if(!s.isFile()||s.isSymbolicLink()||s.size<4||s.size>max)throw Error('Unsafe or oversized object');
}
function unchanged(a,b){
 return a.dev===b.dev&&a.ino===b.ino&&a.size===b.size&&a.mtimeMs===b.mtimeMs&&a.ctimeMs===b.ctimeMs;
}
async function inspect(p,max){
 if(await realpath(p)!==p)throw Error('Unsafe object path');
 const s=await lstat(p);regular(s,max);return s;
}
async function snapshot(p,target,max){
 const s=await inspect(p,max);
 const flags=constants.O_RDONLY|(process.platform==='win32'?0:(constants.O_NOFOLLOW||0));
 const handle=await open(p,flags);
 try{
  const fresh=await handle.stat();regular(fresh,max);
  if(!unchanged(s,fresh))throw Error('Object changed');
  let count=0;const hash=createHash('sha256');
  const check=new Transform({transform(chunk,_,cb){
   count+=chunk.length;if(count>s.size)return cb(Error('Object changed'));hash.update(chunk);cb(null,chunk)
  }});
  await pipeline(handle.createReadStream({autoClose:false}),check,createWriteStream(target,{flags:'wx',mode:0o600}));
  if(count!==s.size||!unchanged(s,await handle.stat())||!unchanged(s,await inspect(p,max)))throw Error('Object changed');
  return {bytes:count,sha256:hash.digest('hex'),stat:s};
 }finally{await handle.close()}
}
async function ensureDestination(dest,initial){
 const current=await lstat(dest);
 if(await realpath(dest)!==dest||!current.isDirectory()||current.isSymbolicLink()||
  current.dev!==initial.dev||current.ino!==initial.ino)throw Error('Unsafe staging destination');
}
async function installLarge(dest,initial,path,enc){
 await ensureDestination(dest,initial);
 const temp=await mkdtemp(join(dest,'.encrypt-tmp-'));
 try{
  const copy=join(temp,'object');
  const got=await snapshot(enc.path,copy,MAX_ARCHIVE_BYTES+36);
  if(got.bytes!==enc.bytes||got.sha256!==enc.encryptedSha256)throw Error('Ciphertext changed');
  const fd=await open(copy,'r+');try{await fd.sync()}finally{await fd.close()}
  await ensureDestination(dest,initial);
  await link(copy,path);
 }finally{await rm(temp,{recursive:true,force:true})}
}
async function stageLarge({input,dest,sku,version,master,resumeExact,expectedSha256}){
 const initial=await lstat(dest);
 await ensureDestination(dest,initial);
 const temp=await mkdtemp(join(tmpdir(),'flux-stage-large-'));
 let enc;
 try{
  const plain=join(temp,'source.zip');
  const sourceProof=await snapshot(input,plain,MAX_ARCHIVE_BYTES);
  const {sha256,bytes}=sourceProof;
  if(resumeExact&&(!/^[a-f0-9]{64}$/.test(expectedSha256||'')||sha256!==expectedSha256))throw Error('Source hash mismatch');
  const id=digest(Buffer.from(JSON.stringify([sku,version,sha256])));
  const file=id+'.fluxenc',objectPath=join(dest,file),receiptPath=join(dest,id+'.json');
  const oldReceipt=await exists(receiptPath),oldObject=await exists(objectPath);
  if(!resumeExact&&(oldReceipt||oldObject)){const e=Error('Object already exists');e.code='EEXIST';throw e;}
  if(oldReceipt&&!oldObject)throw Error('Receipt without encrypted object');
  if(!oldObject){
   enc=await encryptFileVerified({source:plain,master,sku,version,sha256});
   if(enc.bytes!==bytes+36)throw Error('Readback failed');
   try{await installLarge(dest,initial,objectPath,enc);}catch(e){if(!resumeExact||e.code!=='EEXIST')throw e;}
  }
  const cipher=join(temp,'verified.fluxenc');
  const observed=await snapshot(objectPath,cipher,MAX_ARCHIVE_BYTES+36);
  if(observed.bytes!==bytes+36)throw Error('Encrypted size mismatch');
  const verified=await decryptFileVerified({source:cipher,master,sku,version,sha256,bytes});
  await verified.dispose();
  if(!unchanged(observed.stat,await inspect(objectPath,MAX_ARCHIVE_BYTES+36)))throw Error('Object changed');
  const receipt={format:'FLUXENC1',sku,version,sha256,encryptedSha256:observed.sha256,bytes:observed.bytes,file,paymentEnabled:false};
  await ensureDestination(dest,initial);
  if(!(await exists(receiptPath))){
   try{await install(dest,receiptPath,Buffer.from(JSON.stringify(receipt,null,2)+'\n'));}catch(e){if(!resumeExact||e.code!=='EEXIST')throw e;}
  }
  const actual=JSON.parse((await boundedRead(receiptPath,8192)).toString('utf8'));
  if(!actual||Object.keys(actual).length!==Object.keys(receipt).length||Object.keys(receipt).some(k=>actual[k]!==receipt[k]))throw Error('Receipt mismatch');
  return receipt;
 }finally{try{await enc?.dispose()}finally{await rm(temp,{recursive:true,force:true})}}
}
export async function stageArchive({source,output,checkout,sku,version,master,resumeExact=false,expectedSha256}){
 const root=await realpath(checkout),dest=await realpath(output);
 const rel=relative(root,dest);
 if(!rel||(!rel.startsWith('..'+sep)&&rel!=='..'&&!isAbsolute(rel)))throw Error('Output must be outside checkout');
 // Reject symlinked destination before any write.
 if(resolve(output)!==dest||(await lstat(output)).isSymbolicLink())throw Error('Unsafe staging destination');
 const input=await realpath(source);
 if(resolve(source)!==input)throw Error('Unsafe source path');
 const info=await inspect(input,MAX_ARCHIVE_BYTES);
 if(info.size>MAX)return stageLarge({input,dest,sku,version,master,resumeExact,expectedSha256});
 const zip=await boundedRead(input,MAX);
 const sha256=digest(zip);
 if(resumeExact&&(!/^[a-f0-9]{64}$/.test(expectedSha256||'')||sha256!==expectedSha256))throw Error('Source hash mismatch');
 const id=digest(Buffer.from(JSON.stringify([sku,version,sha256])));
 const file=id+'.fluxenc',manifest=id+'.json';
 const objectPath=join(dest,file),receiptPath=join(dest,manifest);
 const oldReceipt=await exists(receiptPath),oldObject=await exists(objectPath);
 if(!resumeExact&&(oldReceipt||oldObject)){const e=Error('Object already exists');e.code='EEXIST';throw e;}
 if(oldReceipt&&!oldObject)throw Error('Receipt without encrypted object');
 if(!oldObject){
  const encrypted=encryptArchive(zip,master,sku,version);
  if(!decryptArchive(encrypted.encrypted,master,sku,version,sha256).equals(zip))throw Error('Readback failed');
  try{await install(dest,objectPath,encrypted.encrypted);}catch(e){if(!resumeExact||e.code!=='EEXIST')throw e;}
 }
 // Read the object from disk, including previous and concurrent writes.
 const ciphertext=await boundedRead(objectPath,MAX+36);
 if(!decryptArchive(ciphertext,master,sku,version,sha256).equals(zip))throw Error('Readback failed');
 const receipt={format:'FLUXENC1',sku,version,sha256,encryptedSha256:digest(ciphertext),bytes:ciphertext.length,file,paymentEnabled:false};
 if(!(await exists(receiptPath))){
  try{await install(dest,receiptPath,Buffer.from(JSON.stringify(receipt,null,2)+'\n'));}catch(e){if(!resumeExact||e.code!=='EEXIST')throw e;}
 }
 const actual=JSON.parse((await boundedRead(receiptPath,8192)).toString('utf8'));
 if(!actual||Object.keys(actual).length!==Object.keys(receipt).length||Object.keys(receipt).some(k=>actual[k]!==receipt[k]))throw Error('Receipt mismatch');
 return receipt;
}
