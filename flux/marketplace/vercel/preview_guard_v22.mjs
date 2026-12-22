// Internal V22 preview gate. No Vercel routes, no live payments, no writes.
const fail=()=>{throw Error('preview commerce disabled')};
export function previewOrigin(env=process.env){
 const isProduction=e=>e.VERCEL_ENV==='production'||e.VERCEL_TARGET_ENV==='production'||
   (e.NODE_ENV==='production'&&(e.VERCEL!=='1'||e.VERCEL_ENV!=='preview'||e.VERCEL_TARGET_ENV!=='preview'));
 // A test seam cannot override the actual production runtime.
 if(isProduction(process.env)||isProduction(env)||env.VERCEL!=='1'||env.VERCEL_ENV!=='preview'||
    env.VERCEL_TARGET_ENV!=='preview'||env.FLUX_MARKET_PREVIEW_TEST_ENABLED!=='true'||
    typeof env.VERCEL_URL!=='string'||!/^[a-z0-9][a-z0-9.-]{0,180}\.vercel\.app$/.test(env.VERCEL_URL))fail();
 const url=new URL('https://'+env.VERCEL_URL);
 if(url.hostname!==env.VERCEL_URL||url.port||url.username||url.password||url.pathname!=='/')fail();
 return url.origin;
}
export function previewDatabaseConfig(env=process.env){
 previewOrigin(env);
 const name=env.FLUX_MARKET_TEST_DATABASE_NAME;
 if(typeof name!=='string'||!/^[a-z][a-z0-9_]{0,50}_test$/.test(name)||
    typeof env.FLUX_MARKET_TEST_DATABASE_URL!=='string'||!env.FLUX_MARKET_TEST_DATABASE_URL)fail();
 const parse=s=>{let u;try{u=new URL(s)}catch{fail()}
  if(!['postgres:','postgresql:'].includes(u.protocol)||!u.hostname||!u.username||!u.password||u.hash)fail();
  return u;
 };
 const test=parse(env.FLUX_MARKET_TEST_DATABASE_URL);
 if(test.pathname!=='/'+name||!['require','verify-ca','verify-full'].includes(test.searchParams.get('sslmode')))fail();
 // Never fall back to the catalogue/admin database. Also reject same database
 // even when credentials differ (operator must provision a separate sandbox).
 if(env.FLUX_MARKET_DATABASE_URL){const other=parse(env.FLUX_MARKET_DATABASE_URL);
  if(test.hostname===other.hostname&&(test.port||'5432')===(other.port||'5432')&&test.pathname===other.pathname)fail();}
 return {name,url:env.FLUX_MARKET_TEST_DATABASE_URL};
}
export function previewCommerceConfig(env=process.env){
 const origin=previewOrigin(env),database=previewDatabaseConfig(env);
 const apiKey=env.FLUX_MARKET_TEST_STRIPE_KEY,orderSecret=env.FLUX_MARKET_TEST_ORDER_SECRET,
  masterHex=env.FLUX_MARKET_TEST_ARCHIVE_MASTER_HEX,policyVersion=env.FLUX_MARKET_TEST_POLICY_VERSION,
  policySha256=env.FLUX_MARKET_TEST_POLICY_SHA256,owner=env.FLUX_MARKET_TEST_RELEASE_OWNER,repo=env.FLUX_MARKET_TEST_RELEASE_REPO;
 if(typeof apiKey!=='string'||!/^(sk|rk|rkcs)_test_[A-Za-z0-9]{12,}$/.test(apiKey)||
    typeof orderSecret!=='string'||! /^[a-fA-F0-9]{64}$/.test(orderSecret)||
    typeof masterHex!=='string'||! /^[a-fA-F0-9]{64}$/.test(masterHex)||masterHex.toLowerCase()===orderSecret.toLowerCase()||
    typeof policyVersion!=='string'||! /^[A-Za-z0-9_.-]{1,64}$/.test(policyVersion)||
    typeof policySha256!=='string'||! /^[a-f0-9]{64}$/.test(policySha256)||
    typeof owner!=='string'||! /^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/.test(owner)||
    typeof repo!=='string'||! /^[A-Za-z0-9_.-]{1,100}$/.test(repo)||repo==='.'||repo==='..')fail();
 return {origin,database,apiKey,orderSecret,master:Buffer.from(masterHex,'hex'),policyVersion,policySha256,owner,repo};
}
// The deployment supplies an independent read-only PostgreSQL credential.
// Read-only grants must also be applied outside this code. No DDL, seeding,
// account creation or migration is ever performed by the preview handler.
export function createPreviewDatabase({env=process.env,poolFactory=async opts=>{
 const {default:pg}=await import('pg');return new pg.Pool(opts);
 }}={}){
 const {name,url}=previewDatabaseConfig(env);
 let pool;
 return {async query(sql,values=[]){
   previewOrigin(env);
   if(typeof sql!=='string'||!/^\s*SELECT\b/i.test(sql))fail();
   if(!pool)pool=Promise.resolve().then(()=>poolFactory({connectionString:url,max:2,connectionTimeoutMillis:4000,
    idleTimeoutMillis:5000,statement_timeout:5000,query_timeout:6000,options:'-c default_transaction_read_only=on'}))
    .catch(e=>{pool=undefined;throw e;});
   const client=await (await pool).connect();
   try{
    // Match the dedicated test database and PostgreSQL's effective read-only
    // mode on the same connection used for the query.
    const {rows:[r]}=await client.query("SELECT current_database() AS database, current_setting('transaction_read_only') AS read_only");
    if(r?.database!==name||r?.read_only!=='on')fail();
    return await client.query(sql,values);
   }finally{client.release()}
  }};
}
