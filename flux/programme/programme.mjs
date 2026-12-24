// Explicit, read-only refresh of public metadata; no local PC, payments or archives.
const sources=[
 ['../metiers/systems.json',d=>{if(!d||Array.isArray(d)||typeof d!=='object'||!Object.values(d).every(Array.isArray))throw Error('systems');return {occupations:Object.keys(d).length,descriptions:Object.values(d).reduce((a,v)=>a+v.length,0)}}],
 ['../sites/sites.json',d=>({sites:unique(d,x=>x.slug)})],
 ['../marketplace/web-inventory-9000.json',d=>({web:unique(d,x=>Array.isArray(x)?x[0]:null)})],
 ['../titan-catalogue/catalogue.json',d=>{const titan=unique(d,x=>x.id);return {titan,qualification:d.filter(x=>x.status==='qualification_pending').length,collision:d.filter(x=>x.status==='collision_review').length}}],
 ['../titan-next/partition-manifest.json',d=>{if(!Array.isArray(d?.partitions)||!d.partitions.every(p=>Number.isSafeInteger(p.domains)&&p.domains>=0))throw Error('manifest');return {domains:d.partitions.reduce((a,p)=>a+p.domains,0),partitions:unique(d.partitions,p=>p.file)}}],
 ['../marketplace/public-catalog.json',d=>{if(d?.schema!==1||!Array.isArray(d.products))throw Error('feed');return {tested:unique(d.products.filter(p=>p.family==='Python'&&p.status==='fixture_tested'),p=>p.sku)}}],
 ['../industrial/public-demos-index.json',d=>({demos:unique(d?.demos,p=>p.path)})]
];
function unique(items,key){if(!Array.isArray(items))throw Error('list');const keys=items.map(key);if(keys.some(x=>typeof x!=='string'||!x)||new Set(keys).size!==keys.length)throw Error('identity');return keys.length;}
export async function refresh(fetcher=fetch){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);
 try{
  const results=await Promise.all(sources.map(async([url,parse])=>{const r=await fetcher(url,{cache:'no-cache',signal:controller.signal});if(!r.ok)throw Error('unavailable');return parse(await r.json());}));
  const values=Object.assign({},...results);
  if(!Object.values(values).every(v=>Number.isSafeInteger(v)&&v>=0))throw Error('invalid count');
  return values;
 }finally{clearTimeout(timer);controller.abort();}
}
if(typeof document!=='undefined'){
 const button=document.getElementById('fp-refresh'),status=document.getElementById('fp-refresh-status');
 button.hidden=false;
 button.addEventListener('click',async()=>{
  button.disabled=true;status.textContent='Lecture des inventaires publics…';
  try{
   const values=await refresh();
   for(const node of document.querySelectorAll('[data-count]'))node.textContent=values[node.dataset.count].toLocaleString('fr-FR');
   document.getElementById('fp-snapshot').textContent='Inventaires publics actualisés le '+new Date().toLocaleString('fr-FR')+'. Les fiches historiques, essais, packs Python et répartitions détaillées restent des relevés datés. Ces ensembles peuvent se recouper : ne pas les additionner. Aucun compteur local ou volume commercial déduit.';
   status.textContent='Inventaires publics actualisés.';
  }catch{status.textContent='Actualisation incomplète : les derniers chiffres affichés sont conservés. Réessayez plus tard.';}
  finally{button.disabled=false;}
 });
}
