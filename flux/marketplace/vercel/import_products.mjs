// Import exact existing commercial metadata, not the technical candidate catalogue.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
const keys=['sku','title','description','family','occupation','tier','price_cents','currency','published'];
export function validate(rows){
  if(!Array.isArray(rows))throw new Error('expected array');
  const seen=new Set();
  return rows.map(r=>{
    if(!r||typeof r!=='object'||!['sku','title','description','family','occupation','tier','currency'].every(k=>typeof r[k]==='string'&&r[k].trim()&&r[k].length<=(k==='description'?20000:256))||
       !/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(r.sku)||seen.has(r.sku)||
       !['Python','Make','Web','Application'].includes(r.family)||!Number.isInteger(r.price_cents)||r.price_cents<=0||r.price_cents>2147483647||
       !/^[a-z]{3}$/.test(r.currency)||typeof r.published!=='boolean')throw new Error('invalid or duplicate commercial metadata');
    seen.add(r.sku);
    return keys.map(k=>r[k]);
  });
}
export async function ingest(client,rows,apply=false){
  const values=validate(rows);
  await client.query(apply?'BEGIN':'BEGIN READ ONLY');
  let existing=0,added=0;
  try{
    for(const row of values){
      const old=await client.query('SELECT '+keys.join(',')+' FROM flux_market.products WHERE sku=$1',[row[0]]);
      if(old.rows.length){
        if(keys.some((k,i)=>old.rows[0][k]!==row[i]))throw new Error('existing SKU conflict');
        existing++;continue;
      }
      if(apply){
        const result=await client.query('INSERT INTO flux_market.products('+keys.join(',')+') VALUES('+keys.map((_,i)=>'$'+(i+1)).join(',')+') ON CONFLICT (sku) DO NOTHING RETURNING sku',row);
        if(result.rowCount!==1)throw new Error('concurrent SKU conflict; retry');
      }
      added++;
    }
    await client.query(apply?'COMMIT':'ROLLBACK');
    return {applied:apply,existing,[apply?'inserted':'would_insert']:added,payment_activation:false};
  }catch(e){await client.query('ROLLBACK');throw e;}
}
async function main(){
  const args=process.argv.slice(2);
  if(![1,2].includes(args.length)||(args.length===2&&args[1]!=='--apply')||!process.env.FLUX_MARKET_ADMIN_DATABASE_URL)throw new Error('usage: node import_products.mjs metadata.jsonl [--apply]; admin database URL required');
  const raw=await readFile(args[0],'utf8');
  const rows=raw.split(/\r?\n/).filter(l=>l.trim()).map(l=>JSON.parse(l));
  validate(rows);
  const {default:pg}=await import('pg');
  const client=new pg.Client({connectionString:process.env.FLUX_MARKET_ADMIN_DATABASE_URL,connectionTimeoutMillis:5000});
  await client.connect();
  try{console.log(JSON.stringify(await ingest(client,rows,args[1]==='--apply')));}
  finally{await client.end();}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main().catch(()=>{console.error('Import refused; verify metadata, database and permissions. No partial import committed.');process.exitCode=1;});
