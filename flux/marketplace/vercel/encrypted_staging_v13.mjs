import {readFile,mkdir,realpath,lstat,open,link,mkdtemp,rm} from 'node:fs/promises';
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
export async function stageArchive({source,output,checkout,sku,version,master,resumeExact=false,expectedSha256}){
 const root=await realpath(checkout),dest=await realpath(output);
 const rel=relative(root,dest);
 if(!rel||(!rel.startsWith('..'+sep)&&rel!=='..'&&!isAbsolute(rel)))throw Error('Output must be outside checkout');
 // Reject symlinked destination before any write.
 if(resolve(output)!==dest||(await lstat(output)).isSymbolicLink())throw Error('Unsafe staging destination');
 const input=await realpath(source);
 if(resolve(source)!==input)throw Error('Unsafe source path');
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
