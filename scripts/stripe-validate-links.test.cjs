const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
test('registry validation rejects unsafe and duplicate entries',()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'flux-stripe-'));
 try{
 const c=path.join(dir,'catalogue.json'),r=path.join(dir,'registry.json');
 fs.writeFileSync(c,JSON.stringify({items:[{sku:'a'},{sku:'b'}]}));
 const entry={price_id:'price_example',link_id:'plink_example',url:'https://buy.stripe.com/example'};
 const run=(data)=>{fs.writeFileSync(r,JSON.stringify(data));return spawnSync(process.execPath,[path.join(__dirname,'stripe-validate-links.cjs'),c,r]).status};
 assert.equal(run({}),0);
 assert.equal(run({a:entry}),0);
 assert.notEqual(run({unknown:entry}),0);
 assert.notEqual(run({a:entry,b:entry}),0);
 assert.notEqual(run({a:{...entry,url:'https://buy.stripe.com/test_example'}}),0);
 assert.notEqual(run({a:{...entry,url:'https://example.com/example'}}),0);
 assert.notEqual(run({a:{...entry,price_id:''}}),0);
 }finally{fs.rmSync(dir,{recursive:true,force:true})}
});
