'use strict';
// Exact same-origin static metadata, never a catalogue of paid products.
globalThis.FluxPublicCatalogue=(()=>{
 const MAX=900000,validSku=/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,184}$/,hex=/^[a-f0-9]{64}$/,prefix=/^[0-9a-f]{1,4}$/,code=/^[A-Z][0-9]{4}$/,types=new Set(['Python','Make','Web','Application']);
 const fail=()=>{throw Error('Catalogue industriel indisponible ou incohérent')};
 const hash=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
 const route=(h,split)=>{let i=1;while(split.has(h.slice(0,i))){if(++i>4)fail()}return h.slice(0,i)};
 const codes=p=>Array.isArray(p?.occupation_codes)?[...new Set(p.occupation_codes.filter(c=>typeof c==='string'&&code.test(c)))]:[];
 const eligible=p=>p&&typeof p.sku==='string'&&validSku.test(p.sku)&&typeof p.title==='string'&&['fixture_tested','technical_candidate'].includes(p.status);
 async function raw(response){
  if(!response.ok)fail();
  const length=response.headers?.get('content-length');
  if(length!==null&&length!==undefined&&(!/^\d+$/.test(length)||Number(length)>MAX))fail();
  if(response.body?.getReader){
   const reader=response.body.getReader(),chunks=[];let total=0;
   try{while(true){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;if(total>MAX){await reader.cancel();fail()}chunks.push(value)}}
   finally{reader.releaseLock()}
   const bytes=new Uint8Array(total);let offset=0;for(const c of chunks){bytes.set(c,offset);offset+=c.byteLength}return bytes
  }
  const bytes=await response.arrayBuffer();if(bytes.byteLength>MAX)fail();return bytes
 }
 const json=b=>JSON.parse(new TextDecoder().decode(b));
 function manifest(d){
  if(!d||d.schema!==2||!Array.isArray(d.split)||!d.shards||typeof d.shards!=='object'||Array.isArray(d.shards))fail();
  const split=new Set(d.split),entries=Object.entries(d.shards).sort(([a],[b])=>a.localeCompare(b));
  if(split.size!==d.split.length||[...split].some(p=>typeof p!=='string'||!prefix.test(p)||p.length>=4||Array.from({length:p.length-1},(_,i)=>p.slice(0,i+1)).some(x=>!split.has(x))))fail();
  let total=0;const observed=new Set();
  for(const [p,e] of entries){
   if(!prefix.test(p)||split.has(p)||Array.from({length:p.length-1},(_,i)=>p.slice(0,i+1)).some(x=>!split.has(x))||!e||e.file!=='public-catalog-parts/'+p+'.json'||!hex.test(e.sha256||'')||!Number.isSafeInteger(e.bytes)||e.bytes<=0||e.bytes>MAX||!Number.isSafeInteger(e.count)||e.count<=0||
    !Array.isArray(e.codes)||e.codes.some(c=>typeof c!=='string'||!code.test(c))||!Array.isArray(e.families)||e.families.some(f=>!types.has(f)))fail();
   total+=e.count;for(const c of e.codes)observed.add(c);
  }
  if(!Number.isSafeInteger(total)||d.count!==total)fail();
  return {split,entries,count:total,observed}
 }
 async function open(fetcher=fetch){
  const r=await fetcher('./public-catalog-manifest.json',{cache:'no-cache'});
  if(r.status===404){
   const f=json(await raw(await fetcher('./public-catalog.json',{cache:'no-cache'})));
   if(f.schema!==1||!Array.isArray(f.products))fail();
   const seen=new Set(),products=f.products.filter(p=>eligible(p)&&!seen.has(p.sku)&&seen.add(p.sku));
   return {mode:'legacy',count:products.length,products,observed:new Set(products.flatMap(codes)),find:async sku=>products.find(p=>p.sku===sku)??null}
  }
  const m=manifest(json(await raw(r)));
  let cached=null;
  async function part(i){
   if(cached?.i===i)return cached.rows;
   const [p,e]=m.entries[i]??[];if(!e)fail();
   const bytes=await raw(await fetcher('./'+e.file,{cache:'no-cache'}));
   if(bytes.byteLength!==e.bytes||await hash(bytes)!==e.sha256)fail();
   const d=json(bytes);if(d.schema!==1||!Array.isArray(d.products)||d.products.length!==e.count)fail();
   const seen=new Set();
   // Verify routing and uniqueness; only the declared technical candidates are shown.
   for(const x of d.products){
    if(!x||typeof x.sku!=='string'||!validSku.test(x.sku)||seen.has(x.sku)||route(await hash(new TextEncoder().encode(x.sku)),m.split)!==p)fail();
    seen.add(x.sku);
   }
   cached={i,rows:d.products};return cached.rows
  }
  async function find(sku){
   if(typeof sku!=='string'||!validSku.test(sku))return null;
   const p=route(await hash(new TextEncoder().encode(sku)),m.split),i=m.entries.findIndex(([k])=>k===p);
   if(i<0)return null;return (await part(i)).find(x=>x.sku===sku&&eligible(x))??null
  }
  async function page(cursor,match,{family='',occupation='',size=30}={}){
   if(!Number.isInteger(size)||size<1||size>30)fail();
   const output=[];let next=null;const start=cursor??{shard:0,row:0};
   if(!Number.isInteger(start.shard)||!Number.isInteger(start.row)||start.shard<0||start.row<0)fail();
   for(let i=start.shard;i<m.entries.length;i++){
    const [,e]=m.entries[i];if(family&&!e.families.includes(family)||occupation&&!e.codes.includes(occupation))continue;
    const rows=await part(i);
    for(let j=i===start.shard?start.row:0;j<rows.length;j++){
     const x=rows[j];if(!eligible(x)||!match(x))continue;
     if(output.length===size){next={shard:i,row:j};return {items:output,next}}
     output.push(x)
    }
   }
   return {items:output,next}
  }
  return {mode:'partitioned',count:m.count,observed:m.observed,find,page}
 }
 return Object.freeze({open,codes})
})();
