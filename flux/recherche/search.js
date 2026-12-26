'use strict';
const $=id=>document.getElementById(id), norm=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const cache=new Map(), size=24, windowSize=96, titleOrder=new Intl.Collator('fr');
let index, generation=0, page=0, rows=[],totalRows=0,windowStart=0,busy=false,partial=false;
let currentFilter=null,anchors=[null],windows=new Map(),snapshotRevisions=new Map(),scanController=null;
async function json(path){const r=await fetch(path);if(!r.ok)throw Error('HTTP '+r.status);return r.json()}
async function segment(s,signal){
 const cached=cache.get(s.file);if(cached){cache.delete(s.file);cache.set(s.file,cached);return cached}
 const pending=(async()=>{
  const response=await fetch('./data/'+s.file,{signal});if(!response.ok)throw Error('HTTP '+response.status);
  const data=await response.json();if(!Array.isArray(data))throw Error('Segment invalide');
  // Vercel/static servers can identify a changed shard across page windows.
  const revision=response.headers?.get('etag')||response.headers?.get('last-modified')||null;
  return {data,revision};
 })().catch(e=>{if(cache.get(s.file)===pending)cache.delete(s.file);throw e});
 cache.set(s.file,pending);if(cache.size>3)cache.delete(cache.keys().next().value);return pending
}
function matchRank(x,tech,state,f){
 if((f.job&&x.code!==f.job)||(f.tech&&tech!==f.tech)||(f.tier&&(x.gamme||'unknown')!==f.tier)||(f.state&&state!==f.state))return null;
 let score=state==='demo'?1:0;if(!f.words.length)return score;
 const title=norm(x.title),name=norm(x.name),benefit=norm(x.benefit),corpus=[norm(x.code),name,title,benefit,norm(tech),norm(x.gamme)].join(' ');
 for(const w of f.words){if(!corpus.includes(w))return null;score+=(title.includes(w)?8:0)+(name.includes(w)?5:0)+(benefit.includes(w)?2:0)}
 return score
}
const shortlist=new Map();try{for(const x of JSON.parse(localStorage.getItem('flux-shortlist-v1')||'[]').slice(0,4))if(x&&typeof x.key==='string')shortlist.set(x.key,x)}catch(e){}
const keyOf=r=>r.sku?'product:'+r.sku:JSON.stringify([r.code,r.title,r.tech,r.gamme,r.url]);
function safeLink(url){try{const u=new URL(url,location.origin);return u.origin===location.origin&&u.pathname.startsWith('/flux/')?u.href:'/flux/'}catch(e){return '/flux/'}}
function renderShortlist(){const root=$('shortlist');root.replaceChildren();$('short-count').textContent=shortlist.size+' / 4 solutions';for(const [key,r] of shortlist){const a=document.createElement('article'),h=document.createElement('h3'),p=document.createElement('p'),m=document.createElement('p'),l=document.createElement('a'),b=document.createElement('button');h.textContent=r.title;p.textContent=r.benefit||r.name;m.textContent=[r.tech,r.gamme||'Gamme non renseignée',r.state==='demo'?'Démonstration':r.state==='catalogued'?'Fiche produit publiée':'Disponibilité non vérifiée'].join(' · ');l.href=safeLink(r.url);l.textContent='Consulter';b.type='button';b.textContent='Retirer';b.onclick=()=>{shortlist.delete(key);saveShortlist();draw()};a.append(h,m,p,l,b);root.append(a)}}
globalThis.FluxProductCompare=Object.freeze({
 add(p){if(!p||typeof p.sku!=='string'||typeof p.title!=='string')return false;
 const record={sku:p.sku,title:p.title,name:'LEVIF FLUX',benefit:typeof p.description==='string'?p.description:'Consulter les fonctionnalités sur la fiche.',tech:p.family,gamme:null,state:'catalogued',url:safeLink('/flux/marketplace/produit.html?sku='+encodeURIComponent(p.sku))};
 const key=keyOf(record);if(shortlist.has(key)){shortlist.delete(key);saveShortlist();draw();return false}
 if(shortlist.size>=4)return false;shortlist.set(key,{...record,key});saveShortlist();draw();return true},
 has(sku){return shortlist.has('product:'+sku)},size(){return shortlist.size}
});
function saveShortlist(){try{localStorage.setItem('flux-shortlist-v1',JSON.stringify([...shortlist.values()]))}catch(e){}renderShortlist();if(typeof document.dispatchEvent==='function')document.dispatchEvent(new Event('flux-shortlist-change'))}
function draw(){const root=$('results');root.replaceChildren();if(!rows.length&&$('status').textContent.startsWith('0 références')){const p=document.createElement('p');p.textContent='Aucune correspondance. Essayez un terme plus général ou retirez un filtre.';root.append(p)}for(const r of rows.slice(page*size-windowStart,(page+1)*size-windowStart)){const a=document.createElement('article'),h=document.createElement('h2'),p=document.createElement('p'),meta=document.createElement('small'),link=document.createElement('a');h.textContent=r.title;p.textContent=r.benefit||r.name;meta.textContent=[r.name,r.tech,r.gamme||'Gamme non renseignée',r.state==='demo'?'Démonstration':r.state==='catalogued'?'Fiche produit publiée':'Disponibilité non vérifiée'].join(' · ');link.href=safeLink(r.url);link.textContent=r.state==='demo'?'Voir la démonstration':'Consulter la fiche';const b=document.createElement('button'),key=keyOf(r);b.type='button';b.textContent=shortlist.has(key)?'Retirer de ma sélection':'Comparer';b.disabled=!shortlist.has(key)&&shortlist.size>=4;b.onclick=()=>{if(shortlist.has(key))shortlist.delete(key);else if(shortlist.size<4)shortlist.set(key,{key,title:r.title,name:r.name,benefit:r.benefit,tech:r.tech,gamme:r.gamme,state:r.state,url:safeLink(r.url)});saveShortlist();draw()};a.append(meta,h,p,link,b);root.append(a)}const navigable=partial?Math.min(totalRows,windowStart+rows.length):totalRows;$('page').textContent=navigable?'Page '+(page+1)+' / '+Math.ceil(navigable/size):'Aucun résultat';$('prev').disabled=busy||page===0;$('next').disabled=busy||(page+1)*size>=navigable}
// Keep at most four pages per ranked window. The same score, French title
// collation and stable traversal order as the previous full-array sort.
function order(a,b){return b.score-a.score||titleOrder.compare(a.title,b.title)||a.ordinal-b.ordinal}
function cursor(x){return {score:x.score,title:x.title,ordinal:x.ordinal}}
function boundedWindow(after){
 const heap=[];
 function swap(a,b){const x=heap[a];heap[a]=heap[b];heap[b]=x}
 function accepts(entry){
  return (!after||order(entry,after)>0)&&(heap.length<windowSize||order(entry,heap[0])<0)
 }
 function add(entry){
  if(heap.length<windowSize){
   let i=heap.push(entry)-1;
   while(i>0){const parent=(i-1)>>1;if(order(heap[parent],heap[i])>=0)break;swap(parent,i);i=parent}
   return
  }
  heap[0]=entry;let i=0;
  while(i*2+1<heap.length){let worst=i*2+1;const right=worst+1;
   if(right<heap.length&&order(heap[right],heap[worst])>0)worst=right;
   if(order(heap[i],heap[worst])>=0)break;swap(i,worst);i=worst
  }
 }
 return {accepts,add,sorted:()=>heap.sort(order)}
}
async function collectWindow(f,after,run,expectedRevisions){
 const selected=boundedWindow(after),revisions=new Map(),signal=scanController?.signal;let total=0,ordinal=0,scanned=0,complete=true,changed=false;
 function consider(x,tech,state,legacy){
  const n=ordinal++,score=matchRank(x,tech,state,f);if(score===null)return;total++;
  const entry={score,title:String(x.title),ordinal:n};
  if(selected.accepts(entry)){
   entry.r={...x,tech,state};
   if(legacy)entry.r.url='/flux/metiers/fiches/'+x.code.toLowerCase()+'/';
   selected.add(entry)
  }
 }
 const yieldTask=()=>new Promise(resolve=>setTimeout(resolve,0));
 try{
  if(!f.tech||f.tech==='Web'){
   for(const [items,state] of [[index.sites,'unknown'],[index.demos,'demo']]){
    for(const x of items){consider(x,'Web',state,false);if(++scanned%4096===0){await yieldTask();if(run!==generation)return null}}
   }
  }
  if(f.tech!=='Web'&&f.tech!=='Application'&&(!f.state||f.state==='unknown')&&(!f.tier||f.tier==='unknown')){
   const techs=f.tech==='Python'||f.tech==='Make'?[f.tech]:['Python','Make'];
   for(const s of index.segments){
    if(run!==generation)return null;if(f.job&&!s.codes.includes(f.job))continue;
    $('status').textContent='Recherche en cours — '+total.toLocaleString('fr-FR')+' correspondances trouvées…';
    const {data,revision}=await segment(s,signal);if(run!==generation)return null;
    const previous=expectedRevisions?.get(s.file);
    if(expectedRevisions?.has(s.file)&&previous!==revision){changed=true;break}
    revisions.set(s.file,revision);
    for(const x of data){
     if(!f.job||x.code===f.job){
      for(const tech of techs)consider(x,tech,'unknown',true)
     }
     if(++scanned%4096===0){await yieldTask();if(run!==generation)return null}
    }
   }
  }
 }catch(e){if(run!==generation)return null;complete=false}
 if(run!==generation)return null;
 const entries=selected.sorted();
 return {rows:entries.map(x=>x.r),last:entries.length?cursor(entries[entries.length-1]):null,total,revisions,complete:complete&&!changed,changed}
}
function remember(start,result){
 const value=result.rows;windows.delete(start);windows.set(start,value);
 if(windows.size>2)windows.delete(windows.keys().next().value);
 if(result.last&&start+value.length<result.total)anchors[(start+windowSize)/windowSize]=result.last;
 return value
}
function showWindow(start,target,value){
 windowStart=start;rows=value;page=target;
}
function statusCount(){
 return totalRows.toLocaleString('fr-FR')+' références indexées — pas un stock commercial confirmé.'
}
async function search(){
 const run=++generation;scanController?.abort();scanController=new AbortController();page=0;rows=[];totalRows=0;windowStart=0;busy=true;partial=false;
 anchors=[null];windows=new Map();snapshotRevisions=new Map();cache.clear();
 currentFilter={job:$('job').value,tech:$('tech').value,tier:$('tier').value,state:$('state').value,words:norm($('q').value).trim().split(/\s+/).filter(Boolean)};
 $('status').textContent='Recherche en cours…';draw();
 const result=await collectWindow(currentFilter,null,run,null);if(!result||run!==generation)return;
 busy=false;totalRows=result.total;partial=!result.complete;snapshotRevisions=result.revisions;
 showWindow(0,0,partial?result.rows:remember(0,result));
 $('status').textContent=partial?'Recherche partielle : '+totalRows.toLocaleString('fr-FR')+' correspondances comptées ; '+rows.length.toLocaleString('fr-FR')+' affichables. Un segment est indisponible.':statusCount();
 draw()
}
async function goPage(target){
 if(busy||target<0||target*size>=totalRows)return;
 const start=Math.floor(target*size/windowSize)*windowSize;
 if(start===windowStart){if(target*size-windowStart>=rows.length)return;page=target;if(!partial)$('status').textContent=statusCount();draw();return}
 if(partial)return;
 const cached=windows.get(start);
 if(cached){windows.delete(start);windows.set(start,cached);showWindow(start,target,cached);$('status').textContent=statusCount();draw();return}
 const after=anchors[start/windowSize];if(start&&!after)return;
 const run=++generation;busy=true;$('status').textContent='Chargement de la page…';draw();
 const result=await collectWindow(currentFilter,after,run,snapshotRevisions);if(!result||run!==generation)return;
 busy=false;
 // A refreshed deployment may change a partition; never silently mix counts
 // or advance a cursor against a different visible catalogue.
 if(!result.complete||result.total!==totalRows||!result.rows.length){
  $('status').textContent=result.changed||result.total!==totalRows&&result.complete?'L’index a changé. Relancez la recherche.':'Page indisponible. Réessayez ou relancez la recherche.';draw();return
 }
 showWindow(start,target,remember(start,result));$('status').textContent=statusCount();draw()
}
$('reset-filters').onclick=()=>{$('filters').reset();history.replaceState(null,'',location.pathname);generation++;scanController?.abort();scanController=null;rows=[];page=0;totalRows=0;windowStart=0;busy=false;partial=false;currentFilter=null;anchors=[null];windows.clear();snapshotRevisions.clear();$('status').textContent='Filtres réinitialisés. Choisissez votre besoin.';draw()};renderShortlist();$('clear-shortlist').onclick=()=>{shortlist.clear();saveShortlist();draw()};$('filters').addEventListener('submit',e=>{e.preventDefault();if(index){const params=new URLSearchParams();for(const id of ['q','job','tech','tier','state'])if($(id).value)params.set(id,$(id).value);history.replaceState(null,'',location.pathname+(params.size?'?'+params.toString():''));search()}});$('prev').onclick=()=>goPage(page-1);$('next').onclick=()=>goPage(page+1);
(async()=>{try{index=await json('./data/public-index.json');const jobs=new Map(Object.entries(index.occupations));for(const items of [index.sites,index.demos])for(const r of items)jobs.set(r.code,r.name);for(const [code,name] of [...jobs].sort((a,b)=>a[1].localeCompare(b[1],'fr'))){const o=document.createElement('option');o.value=code;o.textContent=name+' — '+code;$('job').append(o)}const params=new URLSearchParams(location.search);for(const id of ['q','job','tech','tier','state'])if(params.has(id))$(id).value=params.get(id);$('status').textContent='Index prêt. Choisissez vos filtres puis lancez la recherche.';if(params.size)search()}catch(e){$('status').textContent='Index indisponible. Revenez au catalogue FLUX.'}})();
