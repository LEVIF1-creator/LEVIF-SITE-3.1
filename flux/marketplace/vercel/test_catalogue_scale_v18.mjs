import test from 'node:test';
import assert from 'node:assert/strict';
import {randomBytes} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {makeHandler} from '../../../api/flux-market/catalogue.mjs';
const indexes=['flux_published_sku_c','flux_published_family_sku_c','flux_published_occupation_sku_c','flux_published_tier_sku_c'];
const respond=()=>{let value;let status;const res={setHeader(){},status(n){status=n;return this},json(x){value=x;return this}};return {res,get result(){return {status,value}}}};
async function request(fn,query){const r=respond();await fn({method:'GET',query},r.res);return r.result}
test('catalogue uses bounded keyset pagination, not arbitrary offsets',async()=>{
 let captured;
 const fn=makeHandler('catalogue',{env:{FLUX_MARKET_READ_ONLY:'true',FLUX_MARKET_DATABASE_URL:'stub'},dbQuery:async(sql,values)=>{captured={sql,values};return {rows:Array.from({length:25},(_,i)=>({sku:'A'+String(i).padStart(3,'0'),currency:'eur'}))}}});
 const r=await request(fn,{after:'A012',family:'Python',occupation:'Metier',tier:'Essentiel'});
 assert.equal(r.status,200);assert.equal(r.value.items.length,24);assert.equal(r.value.next,'A023');
 assert.match(captured.sql,/sku COLLATE "C" > \$1/);assert.match(captured.sql,/LIMIT 25/);assert.ok(!captured.sql.includes('OFFSET'));
 assert.deepEqual(captured.values,['A012','Python','Metier','Essentiel']);
});
test('100k synthetic products: exact pagination, filters and plan indexes in isolated PostgreSQL', {skip:!process.env.FLUX_TEST_DATABASE_URL},async()=>{
 const {default:pg}=await import('pg');const client=new pg.Client({connectionString:process.env.FLUX_TEST_DATABASE_URL,connectionTimeoutMillis:10000,query_timeout:60000});
 const schema='flux_scale_test_'+randomBytes(8).toString('hex');let created=false;
 const rewrite=s=>s.replaceAll('flux_market',schema);
 const migration=async name=>rewrite(await readFile(new URL(name,import.meta.url),'utf8'));
 await client.connect();try{
  await client.query('CREATE SCHEMA '+schema);created=true;
  await client.query(await migration('schema.sql'));await client.query(await migration('catalogue_scale_v18.sql'));
  // Synthetic rows are explicitly test-only: no offers, payments, external data or production.
  await client.query(rewrite(`INSERT INTO flux_market.products(sku,title,description,family,occupation,tier,price_cents,currency,published)
    SELECT 'TEST-'||lpad(i::text,6,'0'),'Contrôle '||i,'Essai fictif','Python','Métier '||(i%1000),'Essentiel',3900,'eur',(i%5=0)
    FROM generate_series(1,100000) i`));
  await client.query(rewrite('ANALYZE flux_market.products'));
  const actual=await client.query('SELECT indexname FROM pg_indexes WHERE schemaname=$1',[schema]);for(const n of indexes)assert.ok(actual.rows.some(x=>x.indexname===n));
  const fn=makeHandler('catalogue',{env:{FLUX_MARKET_READ_ONLY:'true',FLUX_MARKET_DATABASE_URL:'stub'},dbQuery:(s,v)=>client.query(rewrite(s),v)});
  const first=await request(fn,{});assert.equal(first.status,200);assert.equal(first.value.items.length,24);assert.equal(first.value.items[0].sku,'TEST-000005');
  const next=await request(fn,{after:first.value.next});assert.equal(next.value.items[0].sku,'TEST-000125');assert.ok(!first.value.items.some(a=>next.value.items.some(b=>a.sku===b.sku)));
  const filtered=await request(fn,{occupation:'Métier 5',family:'Python',tier:'Essentiel'});assert.equal(filtered.value.items.length,24);assert.ok(filtered.value.items.every(x=>x.occupation==='Métier 5'));
  const plan=await client.query(rewrite('EXPLAIN (FORMAT JSON) SELECT sku FROM flux_market.products WHERE published=true AND sku COLLATE "C" > $1 ORDER BY sku COLLATE "C" LIMIT 25'),['TEST-000000']);
  assert.match(JSON.stringify(plan.rows),/flux_published_sku_c/);
 }finally{try{if(created&&/^flux_scale_test_[a-f0-9]{16}$/.test(schema)){await client.query('ROLLBACK');await client.query('DROP SCHEMA '+schema+' CASCADE')}}finally{await client.end()}}
});
