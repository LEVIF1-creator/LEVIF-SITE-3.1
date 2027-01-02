import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const saved=Object.fromEntries(['FLUX_MARKET_READ_ONLY','FLUX_MARKET_DATABASE_URL'].map(k=>[k,process.env[k]]));
function response(){return {headers:{},code:0,body:null,setHeader(k,v){this.headers[k]=v},status(c){this.code=c;return this},json(b){this.body=b;return this}}}
for(const name of ['catalogue','product']){
 const handler=require('../../../api/flux-market/'+name+'.js');
 test(name+' safe read-only entrypoint',async()=>{
  try{
   delete process.env.FLUX_MARKET_READ_ONLY;delete process.env.FLUX_MARKET_DATABASE_URL;
   let r=response();await handler({method:'GET',query:{}},r);assert.equal(r.code,503);assert.equal(r.body.error,'catalogue_not_configured');assert.equal(r.body.checkout,null);assert.equal(r.headers['Cache-Control'],'no-store');assert.equal(r.headers['X-Content-Type-Options'],'nosniff');
   r=response();await handler({method:'POST',query:{}},r);assert.equal(r.code,405);assert.equal(r.headers.Allow,'GET');
   process.env.FLUX_MARKET_READ_ONLY='true';process.env.FLUX_MARKET_DATABASE_URL='postgresql://not-used.invalid/no-database-query';
   r=response();await handler({method:'GET',query:name==='product'?{sku:'!'}:{q:['invalid']}},r);assert.equal(r.code,400);
  }finally{for(const [k,v] of Object.entries(saved)){if(v===undefined)delete process.env[k];else process.env[k]=v}}
 });
}
