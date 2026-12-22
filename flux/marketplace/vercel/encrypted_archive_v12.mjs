import {createCipheriv,createDecipheriv,createHash,hkdfSync,randomBytes} from 'node:crypto';
const MAGIC=Buffer.from('FLUXENC1');
const MAX=4*1024*1024;
function identity(sku,version,hash){
 if(!/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(sku)||!/^[A-Za-z0-9_.-]{1,64}$/.test(version)||!/^[a-f0-9]{64}$/.test(hash)) throw Error('Invalid identity');
 return Buffer.from(JSON.stringify([sku,version,hash]));
}
function key(master,aad){
 if(!Buffer.isBuffer(master)||master.length!==32) throw Error('32-byte master required');
 return Buffer.from(hkdfSync('sha256',master,Buffer.from('FLUX-archive-v1'),aad,32));
}
const digest=b=>createHash('sha256').update(b).digest('hex');
export function encryptArchive(zip,master,sku,version){
 if(!Buffer.isBuffer(zip)||zip.length<4||zip.length>MAX||zip.readUInt32LE(0)!==0x04034b50) throw Error('Invalid or oversized ZIP');
 const sha256=digest(zip),aad=identity(sku,version,sha256),nonce=randomBytes(12);
 const cipher=createCipheriv('aes-256-gcm',key(master,aad),nonce);cipher.setAAD(aad);
 const encrypted=Buffer.concat([MAGIC,nonce,cipher.update(zip),cipher.final(),cipher.getAuthTag()]);
 return {encrypted,sha256,encryptedSha256:digest(encrypted)};
}
export function decryptArchive(blob,master,sku,version,sha256){
 if(!Buffer.isBuffer(blob)||blob.length<40||blob.length>MAX+36||!blob.subarray(0,8).equals(MAGIC)) throw Error('Invalid archive');
 const aad=identity(sku,version,sha256);
 const decipher=createDecipheriv('aes-256-gcm',key(master,aad),blob.subarray(8,20));decipher.setAAD(aad);decipher.setAuthTag(blob.subarray(-16));
 const zip=Buffer.concat([decipher.update(blob.subarray(20,-16)),decipher.final()]);
 if(digest(zip)!==sha256) throw Error('Hash mismatch');
 return zip;
}
