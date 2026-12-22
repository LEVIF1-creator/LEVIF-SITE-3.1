import {readFile,writeFile,mkdir,realpath,stat} from 'node:fs/promises';
import {resolve,relative,isAbsolute,join} from 'node:path';
import {encryptArchive,decryptArchive} from './encrypted_archive_v12.mjs';
import {createHash} from 'node:crypto';
export async function stageArchive({source,output,checkout,sku,version,master}){
 const root=await realpath(checkout),dest=await realpath(output);
 const rel=relative(root,dest);
 if(!rel||(!rel.startsWith('..'+(process.platform==='win32'?'\\':'/'))&&rel!=='..'&&!isAbsolute(rel)))throw Error('Output must be outside checkout');
 const input=await realpath(source);
 if((await stat(input)).size>4*1024*1024)throw Error('Archive exceeds provisional limit');
 const zip=await readFile(input),result=encryptArchive(zip,master,sku,version);
 if(!decryptArchive(result.encrypted,master,sku,version,result.sha256).equals(zip))throw Error('Readback failed');
 const id=createHash('sha256').update(JSON.stringify([sku,version,result.sha256])).digest('hex');
 const file=id+'.fluxenc',manifest=id+'.json';
 await writeFile(join(dest,file),result.encrypted,{flag:'wx',mode:0o600});
 const receipt={format:'FLUXENC1',sku,version,sha256:result.sha256,encryptedSha256:result.encryptedSha256,bytes:result.encrypted.length,file,paymentEnabled:false};
 await writeFile(join(dest,manifest),JSON.stringify(receipt,null,2)+'\n',{flag:'wx',mode:0o600});
 return receipt;
}
