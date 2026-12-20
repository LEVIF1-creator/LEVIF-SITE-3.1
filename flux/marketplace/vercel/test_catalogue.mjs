import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import pg from 'pg';
import {createHash,createHmac} from 'node:crypto';
import {registerTestOrder,claimTestOrder,downloadTestOrder} from './delivery_v10.mjs';
import {makeHandler} from './catalogue.mjs';
import {ingest,validate} from './import_products.mjs';
import {buildQueue,syncOne} from './sync_releases.mjs';
const fixture=(i,published=true)=>({sku:'FLUX-TEST-'+String(i).padStart(3,'0'),title:'Fixture '+i,description:'Test catalogue',family:'Python',occupation:'Test',tier:'Simple',price_cents:2900,currency:'eur',published});
const env={FLUX_MARKET_READ_ONLY:'true',FLUX_MARKET_DATABASE_URL:'fixture',FLUX_CHECKOUT_OPEN:'true'};
async function request(handler,query={},method='GET'){
  const out={headers:{}};
  const res={setHeader:(k,v)=>out.headers[k]=v,status(n){out.status=n;return this;},json(x){out.body=x;return this;}};
  await handler({method,query},res);return out;
}
test('closed by default, read only and no secret leakage',async()=>{
  let calls=0;
  const dbQuery=async()=>{calls++;throw Error('private connection string');};
  assert.equal((await request(makeHandler('catalogue',{env:{},dbQuery}))).status,503);
  assert.equal((await request(makeHandler('catalogue',{env,dbQuery}),{},'POST')).status,405);
  assert.equal(calls,0);
  const r=await request(makeHandler('catalogue',{env,dbQuery}));
  assert.equal(r.status,503);assert.equal(r.body.error,'catalogue_unavailable');assert.equal(calls,1);
});
test('strict input and metadata validation',async()=>{
  const dbQuery=async()=>{throw Error('must not query');};
  assert.equal((await request(makeHandler('product',{env,dbQuery}),{sku:['a','b']})).status,400);
  assert.equal((await request(makeHandler('catalogue',{env,dbQuery}),{q:'x'.repeat(257)})).status,400);
  assert.throws(()=>validate([fixture(1),fixture(1)]));
  assert.throws(()=>validate([{...fixture(1),price_cents:0}]));
  assert.throws(()=>validate([{sku:'FLUX-CANDIDATE',title:'technical'}]));
});
test('PostgreSQL: transactional import, search, pagination, immutable prices, no checkout',async()=>{
  assert.ok(process.env.FLUX_TEST_DATABASE_URL,'disposable PostgreSQL required');
  const db=new pg.Client({connectionString:process.env.FLUX_TEST_DATABASE_URL});
  await db.connect();
  try{
    await db.query(await readFile(new URL('./schema.sql',import.meta.url),'utf8'));
    await db.query(await readFile(new URL('./schema.sql',import.meta.url),'utf8'));
    const rows=Array.from({length:27},(_,i)=>fixture(i,i!==26));
    assert.deepEqual(await ingest(db,rows),{applied:false,existing:0,would_insert:27,payment_activation:false});
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.products')).rows[0].n,0);
    assert.equal((await ingest(db,rows,true)).inserted,27);
    assert.equal((await ingest(db,rows,true)).existing,27);
    await assert.rejects(ingest(db,[fixture(99),{...fixture(1),price_cents:3900}],true),/conflict/);
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.products')).rows[0].n,27);
    const dbQuery=(sql,values)=>db.query(sql,values);
    const catalogue=makeHandler('catalogue',{env,dbQuery}),detail=makeHandler('product',{env,dbQuery});
    const first=await request(catalogue,{family:'Python',q:'Fixture'});
    assert.equal(first.status,200);assert.equal(first.body.items.length,24);
    const second=await request(catalogue,{after:first.body.next});
    assert.equal(second.body.items.length,2);assert.equal(second.body.next,null);
    assert.equal((await request(catalogue,{family:"Python' OR 1=1 --"})).body.items.length,0);
    assert.equal((await request(detail,{sku:fixture(26).sku})).status,404);
    const p=await request(detail,{sku:fixture(1).sku});
    assert.equal(p.body.product.price_cents,2900);assert.equal(p.body.checkout,null);
    assert.equal(p.headers['Cache-Control'],'no-store');
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.offers')).rows[0].n,0);
    const digest='a'.repeat(64),sku=fixture(1).sku;
    const plan={schema:1,commercial_release:false,payment_activation:false,items:[{sku,sha256:digest,object_key:'objects/'+digest+'.zip',status:'ready',bytes:100}]};
    const review={sku,sha256:digest,version:'1',price_cents:2900,currency:'eur',runtime_test:true,business_review:true,privacy_review:true,license_review:true,documentation_review:true,evidence_ref:'fixture'};
    assert.equal(buildQueue(plan,{schema:1,items:[]})[0].status,'awaiting_commercial_review');
    assert.equal(buildQueue(plan,{schema:1,items:[{...review,license_review:false}]})[0].status,'awaiting_commercial_review');
    const item=buildQueue(plan,{schema:1,items:[review]})[0];
    const verify=async x=>'flux-titan/'+x.object_key;
    await assert.rejects(syncOne(db,item,async()=>{throw Error('remote missing');}));
    await assert.rejects(syncOne(db,{...item,price_cents:3900},verify),/price conflict/);
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.releases')).rows[0].n,0);
    assert.equal(await syncOne(db,item,verify),'registered_verified');
    assert.equal(await syncOne(db,item,verify),'already_registered');
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.releases')).rows[0].n,1);
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.offers')).rows[0].n,0);
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.orders')).rows[0].n,0);
    assert.equal((await request(detail,{sku})).body.checkout,null);
    // V10: isolated test orders, no external calls or live offers.
    await db.query(await readFile(new URL('./delivery_v10.sql',import.meta.url),'utf8'));
    await db.query(await readFile(new URL('./delivery_v10.sql',import.meta.url),'utf8'));
    const bytes=Buffer.from('synthetic archive fixture');
    const hash=createHash('sha256').update(bytes).digest('hex');
    const key='flux-titan/objects/'+hash+'.zip';
    await db.query('INSERT INTO flux_market.releases(sku,version,object_key,sha256,verified) VALUES($1,$2,$3,$4,true)',[sku,'test-v10',key,hash]);
    await db.query('INSERT INTO flux_market.offers(link_id,sku,version,price_id,amount,currency,url,enabled) VALUES($1,$2,$3,$4,$5,$6,$7,true)',['plink_fixture',sku,'test-v10','price_fixture',2900,'eur','https://example.invalid/test']);
    const webhookSecret='fixture_webhook_secret_only_1234567890',orderSecret='fixture_order_secret_only_1234567890',now=1800000000;
    const session={id:'cs_test_fixture',livemode:false,mode:'payment',status:'complete',payment_status:'paid',payment_intent:'pi_fixture',payment_link:'plink_fixture',amount_total:2900,currency:'eur',customer_details:{email:'buyer@example.invalid'},line_items:{has_more:false,data:[{quantity:1,price:{id:'price_fixture'}}]}};
    const raw=Buffer.from(JSON.stringify({livemode:false,type:'checkout.session.completed',data:{object:{object:'checkout.session',id:session.id}}}));
    const sign=(body,time=now)=>'t='+time+',v1='+createHmac('sha256',webhookSecret).update(Buffer.concat([Buffer.from(time+'.'),body])).digest('hex');
    const args={raw,signature:sign(raw),webhookSecret,orderSecret,now,retrieveSession:async()=>session};
    await assert.rejects(registerTestOrder(db,{...args,signature:sign(raw,now-301)}));
    await assert.rejects(registerTestOrder(db,{...args,raw:Buffer.from('{}')}));
    for(const patch of [{payment_status:'unpaid'},{amount_total:1},{livemode:true},{currency:'usd'},{line_items:{has_more:true,data:session.line_items.data}}]){
      await assert.rejects(registerTestOrder(db,{...args,retrieveSession:async()=>({...session,...patch})}));
    }
    await db.query('UPDATE flux_market.offers SET enabled=false WHERE link_id=$1',[session.payment_link]);
    await assert.rejects(registerTestOrder(db,args));
    await db.query('UPDATE flux_market.offers SET enabled=true WHERE link_id=$1',[session.payment_link]);
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.orders')).rows[0].n,0);
    assert.deepEqual(await registerTestOrder(db,args),{status:'registered_test'});
    assert.deepEqual(await registerTestOrder(db,args),{status:'already_registered_test'});
    assert.equal((await db.query('SELECT count(*)::int AS n FROM flux_market.orders')).rows[0].n,1);
    const claim={id:session.id,authenticatedEmail:'buyer@example.invalid',orderSecret};
    await assert.rejects(claimTestOrder(db,{...claim,authenticatedEmail:'other@example.invalid'}));
    const token=await claimTestOrder(db,claim);
    const download={...claim,token,readPrivate:async k=>{assert.equal(k,key);return [bytes];}};
    assert.deepEqual((await downloadTestOrder(db,download)).bytes,bytes);
    await assert.rejects(downloadTestOrder(db,{...download,token:'a'.repeat(64)}));
    await assert.rejects(downloadTestOrder(db,{...download,readPrivate:async()=>[Buffer.from('tampered')]}));
    await assert.rejects(downloadTestOrder(db,{...download,readPrivate:async()=>[Buffer.alloc(4000001)]}));
    await db.query('UPDATE flux_market.orders SET revoked=true WHERE session_id=$1',[session.id]);
    await assert.rejects(downloadTestOrder(db,download));
    await assert.rejects(registerTestOrder(db,args));
    assert.equal((await request(detail,{sku})).body.checkout,null);
    await db.query('CREATE ROLE flux_reader NOLOGIN');
    await db.query('GRANT USAGE ON SCHEMA flux_market TO flux_reader');
    await db.query('GRANT SELECT ON flux_market.products TO flux_reader');
    await db.query('SET ROLE flux_reader');
    try{
      assert.equal((await request(detail,{sku:fixture(1).sku})).status,200);
      await assert.rejects(db.query('SELECT * FROM flux_market.orders'),/permission denied/);
      await assert.rejects(db.query('UPDATE flux_market.products SET price_cents=1'),/permission denied/);
    }finally{await db.query('RESET ROLE');}
  }finally{await db.end();}
});
