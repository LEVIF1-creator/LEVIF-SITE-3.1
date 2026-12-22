import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,mkdir,writeFile,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {randomBytes} from 'node:crypto';
import {stageArchive} from './encrypted_staging_v13.mjs';
test('stage outside checkout, preserve original, reject overwrite',async()=>{
 const root=await mkdtemp(join(tmpdir(),'flux-stage-'));
 try{
 const checkout=join(root,'repo'),output=join(root,'private');
 await mkdir(checkout);await mkdir(output);
 const source=join(root,'source.zip'),zip=Buffer.concat([Buffer.from('504b0304','hex'),randomBytes(128)]);
 await writeFile(source,zip);
 const args={source,output,checkout,sku:'TEST-1',version:'v1',master:randomBytes(32)};
 await assert.rejects(stageArchive({...args,output:checkout}));
 const receipt=await stageArchive(args);
 assert.equal(receipt.paymentEnabled,false);
 assert.deepEqual(await readFile(source),zip);
 assert.notDeepEqual(await readFile(join(output,receipt.file)),zip);
 await assert.rejects(stageArchive(args),{code:'EEXIST'});
 }finally{await rm(root,{recursive:true,force:true});}
});
