import test from 'node:test';
import assert from 'node:assert/strict';
import {randomBytes} from 'node:crypto';
import {encryptArchive,decryptArchive} from './encrypted_archive_v12.mjs';
test('authenticated encryption roundtrip and tamper rejection',()=>{
 const zip=Buffer.concat([Buffer.from('504b0304','hex'),randomBytes(1024)]),master=randomBytes(32);
 const a=encryptArchive(zip,master,'SKU-1','v1'),b=encryptArchive(zip,master,'SKU-1','v1');
 assert.notDeepEqual(a.encrypted,b.encrypted);
 assert.deepEqual(decryptArchive(a.encrypted,master,'SKU-1','v1',a.sha256),zip);
 assert.throws(()=>decryptArchive(a.encrypted,randomBytes(32),'SKU-1','v1',a.sha256));
 assert.throws(()=>decryptArchive(a.encrypted,master,'SKU-2','v1',a.sha256));
 const tampered=Buffer.from(a.encrypted);tampered[25]^=1;
 assert.throws(()=>decryptArchive(tampered,master,'SKU-1','v1',a.sha256));
 assert.throws(()=>encryptArchive(Buffer.alloc(10),master,'SKU-1','v1'));
});
