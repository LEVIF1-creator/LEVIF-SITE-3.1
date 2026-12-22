// Read-only key recovery proof for FLUXENC1 archives on a local stage.
import {readdir,lstat,realpath} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {resolve,join} from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {decryptFileVerified,MAX_ARCHIVE_BYTES} from './verified_transport_v16.mjs';
const hash=b=>createHash('sha256').update(b).digest('hex');
async function exists(p){try{return await lstat(p)}catch(e){if(e.code==='ENOENT')return null;throw e;}}
async function bounded(p,max,collect=false){
 const s=await lstat(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>max||await realpath(p)!==resolve(p))throw Error('object unsafe');
 const h=createHash('sha256'),parts=[];let n=0;
 for await(const b of createReadStream(p,{highWaterMark:256*1024})){
  n+=b.length;if(n>max)throw Error('object exceeds limit');h.update(b);if(collect)parts.push(b);
 }
 if(n!==s.size)throw Error('object changed');
 return {bytes:n,sha256:h.digest('hex'),data:collect?Buffer.concat(parts):null};
}
export async function verify(root,master){
 const abs=resolve(root),dir=await exists(abs);
 if(!dir)return {verified:true,count:0};
 if(!dir.isDirectory()||dir.isSymbolicLink()||await realpath(abs)!==abs)throw Error('directory unsafe');
 const names=await readdir(abs);
 const files=names.filter(x=>x.endsWith('.fluxenc'));
 const receipts=names.filter(x=>x.endsWith('.json')&&x!=='.verification-cursor.json');
 if(files.length!==receipts.length||names.some(x=>x.startsWith('.encrypt-tmp-')))throw Error('incomplete transaction');
 for(const name of files){
  if(!/^[a-f0-9]{64}\.fluxenc$/.test(name))throw Error('bad object name');
  const id=name.slice(0,-8);
  const rec=JSON.parse((await bounded(join(abs,id+'.json'),8192,true)).data.toString('utf8'));
  if(rec.format!=='FLUXENC1'||rec.file!==name||rec.paymentEnabled!==false||
     hash(Buffer.from(JSON.stringify([rec.sku,rec.version,rec.sha256])))!==id||
     !Number.isSafeInteger(rec.bytes)||rec.bytes<40||rec.bytes>MAX_ARCHIVE_BYTES+36)throw Error('bad receipt');
  const source=join(abs,name);
  const match=async()=>{const blob=await bounded(source,MAX_ARCHIVE_BYTES+36);
   if(blob.bytes!==rec.bytes||blob.sha256!==rec.encryptedSha256)throw Error('ciphertext changed');};
  await match();
  const proof=await decryptFileVerified({source,master,sku:rec.sku,version:rec.version,sha256:rec.sha256,bytes:rec.bytes-36});
  try{await match();}finally{await proof.dispose();}
 }
 return {verified:true,count:files.length};
}
if(process.argv[1]&&resolve(process.argv[1])===resolve(fileURLToPath(import.meta.url))){
 let master;
 try{
  const k=process.env.FLUX_ARCHIVE_MASTER_HEX;
  if(!/^[a-fA-F0-9]{64}$/.test(k||''))throw Error('invalid key');
  master=Buffer.from(k,'hex');
  console.log(JSON.stringify(await verify(process.argv[2],master)));
 }catch(e){console.error('Archive recovery proof refused');process.exitCode=1}
 finally{master?.fill(0)}
}
