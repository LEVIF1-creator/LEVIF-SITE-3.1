import test from 'node:test';
import assert from 'node:assert/strict';
import {randomBytes,createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {createTestConsentStore} from './consent_v17.mjs';
const hash=x=>createHash('sha256').update(x).digest('hex');
const testId='cs_test_Consent1',email='consent@example.invalid',session=randomBytes(32).toString('base64url'),policyVersion='v1',policySha256='a'.repeat(64),acceptanceRef='accepted1',confirmationRef='delivered1',acceptedAt=1000;
const opts={session,id:testId,acceptanceProof:acceptanceRef,confirmationProof:confirmationRef};
function tools(db){
 let clock=1005,aFields={},cFields={};
 const acceptance={orderId:testId,email,policyVersion,policySha256,acceptanceRef,acceptanceSha256:'b'.repeat(64),acceptedAt,explicitAcceptance:true,immediatePerformanceAt:acceptedAt,lossAcknowledgedAt:acceptedAt};
 const confirmation={orderId:testId,email,policyVersion,policySha256,acceptanceRef,acceptanceSha256:'b'.repeat(64),confirmationRef,confirmationSha256:'c'.repeat(64),confirmedAt:1001,durableDeliveryVerified:true};
 const base={mode:'test',db,policyVersion,policySha256,expiresAfterSeconds:60,now:()=>clock,verifyAcceptance:async q=>{assert.equal(q.proofRef,acceptanceRef);return {...acceptance,...aFields}},verifyConfirmation:async q=>{assert.equal(q.proofRef,confirmationRef);return {...confirmation,...cFields}}};
 return {store:createTestConsentStore(base),base,tick:v=>clock=v,accept:v=>aFields=v,confirm:v=>cFields=v};
}
function fakeDb(){
 let row=null,revoked=false,sessionExpires=2000,orderRevoked=false,orderExists=true;
 const goodSession=(h,n)=>h===hash(session)&&n<sessionExpires;
 function recordMatches(a){return row&&row.every((v,i)=>v===a[i]);}
 const db={async query(sql,a){
  if(sql.startsWith('SELECT c.email'))return {rows:goodSession(a[0],a[1])?[{email}]:[]};
  if(sql.startsWith('INSERT INTO')){if(!row&&goodSession(a[11],a[12])&&orderExists&&!orderRevoked){row=a.slice(0,11);return {rows:[{session_id:testId}]}}return {rows:[]}}
  if(sql.startsWith('SELECT c.session_id AS'))return {rows:row&&!revoked&&!orderRevoked&&row[0]===a[0]&&row[1]===a[1]&&row[2]===a[2]&&row[3]===a[3]&&row[10]>a[4]?[{orderId:row[0],email:row[1],policyVersion:row[2],acceptedAt:String(row[6]),expiresAt:String(row[10]),revoked:false}]:[]}
  if(sql.startsWith('SELECT c.session_id'))return {rows:recordMatches(a)&&!revoked&&!orderRevoked&&goodSession(a[11],a[12])&&row[10]>a[12]?[{session_id:testId}]:[]}
  if(sql.startsWith('UPDATE')){if(row&&!revoked&&goodSession(a[4],a[3])){revoked=true;return {rows:[{session_id:testId}]}}return {rows:[]}}
  throw Error('unexpected SQL');
 }};
 return {db,expire:()=>sessionExpires=0,orderRevoke:()=>orderRevoked=true,noOrder:()=>orderExists=false};
}
const read={id:testId,email,policyVersion};
test('missing consent denies; exact evidence recorded, idempotent and readable',async()=>{
 const {store}=tools(fakeDb().db);assert.equal(await store.readConsent(read),null);
 assert.equal((await store.recordConsent(opts)).status,'recorded_test');
 assert.equal((await store.recordConsent(opts)).status,'already_recorded_test');
 assert.deepEqual(await store.readConsent(read),{orderId:testId,email,policyVersion,acceptedAt,expiresAt:1060,revoked:false});
 assert.equal(await store.readConsent({...read,email:'other@example.invalid'}),null);
});
test('boolean/browser assertions, wrong identity, missing acknowledgement and mismatched policy refused',async()=>{
 for(const bad of [{explicitAcceptance:false},{lossAcknowledgedAt:0},{immediatePerformanceAt:0},{email:'other@example.invalid'},{orderId:'cs_test_Other'},{policySha256:'d'.repeat(64)},{acceptedAt:2000}]){
  const t=tools(fakeDb().db);t.accept(bad);await assert.rejects(t.store.recordConsent(opts));assert.equal(await t.store.readConsent(read),null);
 }
 const t=tools(fakeDb().db);await assert.rejects(t.store.recordConsent({...opts,acceptanceProof:true}));
});
test('independent verified durable confirmation mandatory and bound to acceptance',async()=>{
 for(const bad of [{durableDeliveryVerified:false},{confirmationSha256:'garbage'},{acceptanceSha256:'d'.repeat(64)},{confirmationRef:'wrong'},{confirmedAt:999},{confirmedAt:2000}]){
  const t=tools(fakeDb().db);t.confirm(bad);await assert.rejects(t.store.recordConsent(opts));assert.equal(await t.store.readConsent(read),null);
 }
});
test('order/session mismatch, expiry, revoked order and revocation retained',async()=>{
 let f=fakeDb(),t=tools(f.db);f.noOrder();await assert.rejects(t.store.recordConsent(opts));
 f=fakeDb();t=tools(f.db);f.expire();await assert.rejects(t.store.recordConsent(opts));
 f=fakeDb();t=tools(f.db);await t.store.recordConsent(opts);t.tick(1060);assert.equal(await t.store.readConsent(read),null);await assert.rejects(t.store.recordConsent(opts));
 f=fakeDb();t=tools(f.db);await t.store.recordConsent(opts);f.orderRevoke();assert.equal(await t.store.readConsent(read),null);
 f=fakeDb();t=tools(f.db);await t.store.recordConsent(opts);assert.equal((await t.store.revokeConsent({session,id:testId})).status,'revoked_test');assert.equal(await t.store.readConsent(read),null);await assert.rejects(t.store.recordConsent(opts));
});
test('no production mode or missing verification adapter',()=>{
 const t=tools(fakeDb().db);assert.throws(()=>createTestConsentStore({...t.base,mode:'live'}));assert.throws(()=>createTestConsentStore({...t.base,verifyConfirmation:false}));
});
// Optional disposable PostgreSQL recipe. It uses a randomly named isolated
// schema (never flux_market), only its own synthetic data, and cleans ONLY that schema.
// CI must supply a dedicated test database URL and the existing pg dependency.
test('PostgreSQL real migrations and adapter integration', {skip:!process.env.FLUX_TEST_DATABASE_URL},async()=>{
 const schema='flux_consent_test_'+randomBytes(8).toString('hex');
 const {default:pg}=await import('pg');
 const client=new pg.Client({connectionString:process.env.FLUX_TEST_DATABASE_URL,connectionTimeoutMillis:5000,query_timeout:15000});
 const rewrite=x=>x.replaceAll('flux_market',schema);
 const migration=n=>rewrite(readFileSync(new URL(n,import.meta.url),'utf8'));
 const db={query:(sql,a=[])=>client.query(rewrite(sql),a)};
 await client.connect();
 let created=false;
 try{
  await client.query('CREATE SCHEMA '+schema+';');created=true;
  for(const name of ['schema.sql','delivery_v10.sql','accounts_v11.sql','consent_v17.sql'])await client.query(migration(name));
  await client.query(rewrite(`
   INSERT INTO flux_market.products VALUES('CONSENT-TEST','test','test','Python','test','test',100,'eur',true);
   INSERT INTO flux_market.releases VALUES('CONSENT-TEST','v1','test-object','${'d'.repeat(64)}',true);
   INSERT INTO flux_market.offers VALUES('plink_Consent','CONSENT-TEST','v1','price_Consent',100,'eur','https://example.invalid',true);
   INSERT INTO flux_market.orders VALUES('${testId}','plink_Consent','${email}','unique-token',998,false);
   INSERT INTO flux_market.test_order_receipts VALUES('${testId}','pi_Consent','plink_Consent','CONSENT-TEST','v1',100,'eur','${'d'.repeat(64)}');
   INSERT INTO flux_market.test_customers VALUES('customer1','${email}',999);
   INSERT INTO flux_market.test_customer_sessions VALUES('${hash(session)}','customer1',2000);
  `));
  const {store}=tools(db);
  assert.equal(await store.readConsent(read),null);
  assert.equal((await store.recordConsent(opts)).status,'recorded_test');
  assert.equal((await store.recordConsent(opts)).status,'already_recorded_test');
  assert.equal((await store.readConsent(read)).expiresAt,1060);
  assert.equal((await store.revokeConsent({session,id:testId})).status,'revoked_test');
  assert.equal(await store.readConsent(read),null);
  await assert.rejects(store.recordConsent(opts));
 } finally{
  try{await client.query('ROLLBACK');if(created&&/^flux_consent_test_[a-f0-9]{16}$/.test(schema))await client.query('DROP SCHEMA IF EXISTS '+schema+' CASCADE;')}finally{await client.end();}
 }
});

