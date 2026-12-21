// Explicit operator synchronization. No product creation, publication, Stripe or orders.
import {readFile,lstat,realpath} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {credentials,verifyStored} from './transfer_blobs.mjs';
const reviews=['runtime_test','business_review','privacy_review','license_review','documentation_review'];
export function buildQueue(plan,reviewDoc){
  if(plan.schema!==1||plan.commercial_release!==false||plan.payment_activation!==false||!Array.isArray(plan.items)||reviewDoc.schema!==1||!Array.isArray(reviewDoc.items))throw Error('invalid review input');
  const byKey=new Map();
  for(const r of reviewDoc.items){
    if(!r||typeof r.sku!=='string'||!/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(r.sku)||typeof r.sha256!=='string'||!/^[a-f0-9]{64}$/.test(r.sha256)||typeof r.version!=='string'||!/^[A-Za-z0-9_.-]{1,80}$/.test(r.version)||!Number.isSafeInteger(r.price_cents)||r.price_cents<=0||r.price_cents>2147483647||typeof r.currency!=='string'||!/^[a-z]{3}$/.test(r.currency))throw Error('invalid commercial review');
    const k=r.sku+'|'+r.sha256;
    if(byKey.has(k))throw Error('duplicate commercial review');
    byKey.set(k,r);
  }
  return plan.items.map(item=>{
    const r=byKey.get(item.sku+'|'+item.sha256);
    const result={sku:item.sku,sha256:item.sha256,status:item.status};
    if(item.status!=='ready')return result;
    if(!r||!reviews.every(k=>r[k]===true)||typeof r.evidence_ref!=='string'||!r.evidence_ref.trim())return {...result,status:'awaiting_commercial_review'};
    return {...result,version:r.version,price_cents:r.price_cents,currency:r.currency,bytes:item.bytes,object_key:item.object_key,status:'ready_for_remote_verification'};
  });
}
export async function syncOne(db,item,verify){
  if(item.status!=='ready_for_remote_verification')throw Error('not reviewed');
  const key=await verify(item);
  if(key!=='flux-titan/objects/'+item.sha256+'.zip')throw Error('invalid remote key');
  await db.query('BEGIN');
  try{
    const p=await db.query('SELECT price_cents,currency FROM flux_market.products WHERE sku=$1 FOR UPDATE',[item.sku]);
    if(p.rows.length!==1||p.rows[0].price_cents!==item.price_cents||p.rows[0].currency!==item.currency)throw Error('missing product or price conflict');
    const old=await db.query('SELECT object_key,sha256,verified FROM flux_market.releases WHERE sku=$1 AND version=$2 FOR UPDATE',[item.sku,item.version]);
    let status='already_registered';
    if(old.rows.length){
      if(old.rows[0].object_key!==key||old.rows[0].sha256!==item.sha256||old.rows[0].verified!==true)throw Error('immutable release conflict');
    }else{
      const r=await db.query('INSERT INTO flux_market.releases(sku,version,object_key,sha256,verified) VALUES($1,$2,$3,$4,true) ON CONFLICT DO NOTHING RETURNING sku',[item.sku,item.version,key,item.sha256]);
      if(r.rowCount!==1)throw Error('concurrent or object ownership conflict');
      status='registered_verified';
    }
    await db.query('COMMIT');return status;
  }catch(e){await db.query('ROLLBACK');throw e;}
}
async function readPrivate(path){
  const s=await lstat(path);
  if(!s.isFile()||s.isSymbolicLink()||s.size>16_000_000||await realpath(path)!==path)throw Error('invalid review file');
  return JSON.parse(await readFile(path,'utf8'));
}
async function main(){
  const args=process.argv.slice(2);
  if(![1,2].includes(args.length)||(args.length===2&&args[1]!=='--apply'))throw Error('usage: node sync_releases.mjs TITAN-DATA [--apply]');
  const state=resolve(args[0]),python=process.env.FLUX_PYTHON_EXECUTABLE||(process.platform==='win32'?'py':'python3');
  const pyArgs=process.platform==='win32'&&!process.env.FLUX_PYTHON_EXECUTABLE?['-3.12']:[];
  const proc=spawnSync(python,[...pyArgs,fileURLToPath(new URL('./plan_blob_transfer.py',import.meta.url)),state],{encoding:'utf8',timeout:300000,maxBuffer:32_000_000,windowsHide:true});
  if(proc.status!==0)throw Error('local plan refused');
  const reviewDoc=await readPrivate(join(state,'blob-release-reviews.json')).catch(e=>{if(e.code==='ENOENT')return {schema:1,items:[]};throw e;});
  const queue=buildQueue(JSON.parse(proc.stdout),reviewDoc);
  const apply=args[1]==='--apply';
  const counts={};for(const item of queue)counts[item.status]=(counts[item.status]||0)+1;
  const report={schema:1,applied:apply,counts,items:[],publication_changed:false,payment_activation:false};
  if(!apply){console.log(JSON.stringify(report));return;}
  if(process.env.FLUX_RELEASE_SYNC_ENABLED!=='true'||!process.env.FLUX_MARKET_ADMIN_DATABASE_URL)throw Error('release sync not authorized');
  const {store,token}=credentials(process.env);
  const limit=Number(process.env.FLUX_RELEASE_SYNC_MAX_ITEMS||'10');
  if(!Number.isSafeInteger(limit)||limit<1||limit>50)throw Error('invalid sync budget');
  const {default:pg}=await import('pg'),blob=await import('@vercel/blob');
  const db=new pg.Client({connectionString:process.env.FLUX_MARKET_ADMIN_DATABASE_URL,connectionTimeoutMillis:5000,statement_timeout:5000});
  await db.connect();
  try{
    let attempts=0;
    for(const item of queue){
      if(item.status!=='ready_for_remote_verification')continue;
      // Existing records are checked without another Blob read. This is historical evidence only.
      const old=await db.query('SELECT object_key,sha256,verified FROM flux_market.releases WHERE sku=$1 AND version=$2',[item.sku,item.version]);
      if(old.rows.length){
        const p=await db.query('SELECT price_cents,currency FROM flux_market.products WHERE sku=$1',[item.sku]);
        if(old.rows[0].object_key!=='flux-titan/'+item.object_key||old.rows[0].sha256!==item.sha256||old.rows[0].verified!==true||p.rows[0]?.price_cents!==item.price_cents||p.rows[0]?.currency!==item.currency)throw Error('existing release conflict');
        report.items.push({sku:item.sku,version:item.version,status:'previously_registered'});continue;
      }
      if(attempts>=limit)break;attempts++;
      try{
        const status=await syncOne(db,item,x=>verifyStored(x,store,token,blob));
        report.items.push({sku:item.sku,version:item.version,status});
      }catch{report.items.push({sku:item.sku,version:item.version,status:'deferred_or_conflict'});process.exitCode=1;break;}
    }
  }finally{await db.end();}
  console.log(JSON.stringify(report));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main().catch(()=>{console.error('Release synchronization refused or deferred. No payment activated.');process.exitCode=1;});
