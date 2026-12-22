'use strict';
// Synthetic tests only: no files generated for publication, no network/Stripe/Make.
// Run: node --max-old-space-size=128 --test .github/scripts/test-flux-search-scale.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const {performance}=require('node:perf_hooks');
const source=fs.readFileSync(path.join(__dirname,'../../flux/recherche/search.js'),'utf8');
class Element {
 constructor(tag='div'){this.tag=tag;this.children=[];this.value='';this.textContent='';this.disabled=false;this.events=new Map()}
 append(...children){this.children.push(...children)}
 replaceChildren(...children){this.children=children}
 addEventListener(name,fn){this.events.set(name,fn)}
 reset(){}
}
async function harness(index,provider,{url=''}={}){
 const nodes=new Map(),storage=new Map(),requests=[],signals=[],failed=new Set(),revision=new Map();
 const $=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id)};
 const location={origin:'https://test.invalid',pathname:'/flux/recherche/',search:url};
 const fetch=async (p,options)=>{
  requests.push(p);if(options?.signal)signals.push(options.signal);
  if(p.endsWith('/public-index.json'))return {ok:true,json:async()=>index,headers:{get:()=>null}};
  const file=p.split('/').pop();
  if(failed.has(file))return {ok:false,status:503,json:async()=>{throw Error('refus')}};
  const data=await provider(file);
  return {ok:true,status:200,json:async()=>data,headers:{get:n=>n==='etag'?(revision.get(file)||'"v1"'):null}};
 };
 const context=vm.createContext({document:{getElementById:$,createElement:t=>new Element(t)},fetch,URL,URLSearchParams,Intl,
   localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)},
   location,history:{replaceState(){}},setTimeout,AbortController,console});
 vm.runInContext(source,context,{filename:'search.js'});
 for(let i=0;i<100&&!$('status').textContent.startsWith('Index prêt');i++)await new Promise(r=>setImmediate(r));
 assert.match($('status').textContent,/^Index prêt/);
 const read=expr=>vm.runInContext(expr,context);
 const view=()=>Array.from(read('rows.slice(page*size-windowStart,(page+1)*size-windowStart)'),r=>[r.code,r.title,r.benefit,r.tech,r.state,r.url]);
 const stats=()=>JSON.parse(read('JSON.stringify({page,totalRows,windowStart,retained:rows.length,cachedRows:[...windows.values()].reduce((s,w)=>s+w.length,0),cacheSize:cache.size,busy,partial})'));
 return {$,read,requests,signals,failed,revision,view,stats,
  async search(f={}){for(const id of ['q','job','tech','tier','state'])$(id).value=f[id]||'';await read('search()')},
  async go(page){await read('goPage('+Number(page)+')')}
 };
}
const norm=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
function reference(index,parts,{q='',job='',tech='',tier='',state=''}={}){
 const words=norm(q).trim().split(/\s+/).filter(Boolean);
 const matches=r=>(!job||r.code===job)&&(!tech||r.tech===tech)&&(!tier||(r.gamme||'unknown')===tier)&&(!state||r.state===state)&&words.every(w=>norm([r.code,r.name,r.title,r.benefit,r.tech,r.gamme].join(' ')).includes(w));
 const rank=r=>words.reduce((score,w)=>score+(norm(r.title).includes(w)?8:0)+(norm(r.name).includes(w)?5:0)+(norm(r.benefit).includes(w)?2:0),0)+(r.state==='demo'?1:0);
 let rows=[];
 if(!tech||tech==='Web')rows.push(...index.sites.map(x=>({...x,tech:'Web',state:'unknown'})),...index.demos.map(x=>({...x,tech:'Web',state:'demo'})));
 if(tech!=='Web'&&(!state||state==='unknown')&&(!tier||tier==='unknown')){
  for(const s of index.segments){
   if(job&&!s.codes.includes(job))continue;
   for(const x of parts[s.file])for(const t of ['Python','Make'])rows.push({...x,tech:t,state:'unknown',url:'/flux/metiers/fiches/'+x.code.toLowerCase()+'/'});
  }
 }
 return rows.filter(matches).sort((a,b)=>rank(b)-rank(a)||String(a.title).localeCompare(String(b.title),'fr')).map(r=>[r.code,r.title,r.benefit,r.tech,r.state,r.url]);
}
function small(){
 const segments=Array.from({length:6},(_,i)=>({file:'synthetic-'+i+'.json',codes:[i%2?'A2':'A1']}));
 const parts=Object.fromEntries(segments.map((s,i)=>[s.file,Array.from({length:50},(_,j)=>({code:s.codes[0],name:j%3?'Gestion':'Facturation',title:['Éléments stock','Elements stock','Facture','Stock','Camion'][j%5],benefit:'lot fictif '+i+' '+j}))]));
 const index={segments,occupations:{A1:'Métier 1',A2:'Métier 2'},sites:[{code:'web',name:'Site',title:'Stock',benefit:'site fictif',url:'/flux/sites/test/'}],demos:[{code:'demo',name:'Démo',title:'Stock',benefit:'démo fictive',gamme:'essentiel',url:'/flux/web-library/test/'}]};
 return {index,parts}
}
test('exact old full sort across bounded windows, stable ties, filters, previous/next',async()=>{
 const {index,parts}=small();const h=await harness(index,file=>parts[file]);
 for(const f of [{},{q:'elements stock'},{job:'A2',tech:'Make',state:'unknown'},{tech:'Web',tier:'essentiel',state:'demo'},{q:'aucun-texte'}]){
  await h.search(f);const expected=reference(index,parts,f);assert.equal(h.stats().totalRows,expected.length);
  const pages=Math.ceil(expected.length/24);
  for(let i=0;i<pages;i++){await h.go(i);assert.deepEqual(h.view(),expected.slice(i*24,(i+1)*24));assert.ok(h.stats().retained<=96);assert.ok(h.stats().cachedRows<=192);assert.ok(h.stats().cacheSize<=3)}
  for(let i=pages-1;i>=0;i--){await h.go(i);assert.deepEqual(h.view(),expected.slice(i*24,(i+1)*24))}
 }
});
test('job skips other index shards; incomplete search is labelled and bounded',async()=>{
 const {index,parts}=small();const h=await harness(index,file=>parts[file]);
 h.requests.length=0;await h.search({job:'A2'});assert.deepEqual(h.requests,index.segments.filter(s=>s.codes.includes('A2')).map(s=>'./data/'+s.file));
 h.read('cache.clear()');h.failed.add(index.segments[2].file);await h.search({});
 assert.equal(h.stats().partial,true);assert.match(h.$('status').textContent,/Recherche partielle/);assert.ok(h.stats().retained<=96);
 await h.go(3);assert.equal(h.stats().page,3);assert.equal(h.$('next').disabled,true);await h.go(4);assert.equal(h.stats().page,3);
});
test('changed shard on next window does not silently mix pages',async()=>{
 const {index,parts}=small();const h=await harness(index,file=>parts[file]);await h.search({});
 await h.go(3);const previous=h.view();h.revision.set(index.segments[0].file,'"v2"');
 await h.go(4);assert.equal(h.stats().page,3);assert.deepEqual(h.view(),previous);assert.match(h.$('status').textContent,/index a changé/);
});
test('a replaced query discards the delayed previous scan',async()=>{
 const {index,parts}=small();let unblock,entered;
 const gate=new Promise(r=>unblock=r);const started=new Promise(r=>entered=r);
 let hold=true;
 const h=await harness(index,async file=>{if(hold){hold=false;entered();await gate}return parts[file]});
 const old=h.search({q:'stock'});await started;
 await h.search({tech:'Web',state:'demo'});const fresh=h.view();assert.equal(h.signals[0].aborted,true);
 unblock();await old;
 assert.equal(h.stats().totalRows,1);assert.deepEqual(h.view(),fresh);assert.match(h.$('status').textContent,/^1 référence/);
});
test('real repository catalogue data matches the former full sort, without network',async()=>{
 const root=path.join(__dirname,'../../flux/recherche/data');
 const index=JSON.parse(fs.readFileSync(path.join(root,'public-index.json'),'utf8'));
 const parts=Object.fromEntries(index.segments.map(s=>[s.file,JSON.parse(fs.readFileSync(path.join(root,s.file),'utf8'))]));
 const h=await harness(index,file=>parts[file]);
 const firstCode=Object.keys(index.occupations)[0];
 const filters=[{}, {q:'stock'}, {q:'facture',tech:'Python'}, {job:firstCode,tech:'Make'}, {tech:'Web',state:'demo'}];
 for(const f of filters){
  const expected=reference(index,parts,f);await h.search(f);
  assert.equal(h.stats().totalRows,expected.length);
  for(let page=0;page<Math.min(5,Math.ceil(expected.length/24));page++){await h.go(page);assert.deepEqual(h.view(),expected.slice(page*24,(page+1)*24))}
 }
 console.log(JSON.stringify({repositoryData:true,legacyRows:Object.values(parts).reduce((n,rows)=>n+rows.length,0),indexed:reference(index,parts).length,sites:index.sites.length,demos:index.demos.length,commercialProof:false}));
});
test('1.5 million synthetic references under capped heap; exact first and fifth pages',async()=>{
 const base=750000, shards=64, segments=Array.from({length:shards},(_,i)=>({file:'part-'+i,codes:['TEST']}));
 const index={segments,occupations:{TEST:'Fictif (test uniquement)'},sites:[],demos:[]};
 const h=await harness(index,file=>{const i=Number(file.split('-')[1]),start=Math.floor(i*base/shards),end=Math.floor((i+1)*base/shards);return Array.from({length:end-start},(_,j)=>({code:'TEST',name:'Métier fictif',title:'Synthétique '+String(base-start-j).padStart(6,'0'),benefit:'Données de test non publiées'}))});
 const t=performance.now();
 await h.search({});const firstMs=performance.now()-t;
 assert.equal(h.stats().totalRows,1500000);
 assert.equal(h.stats().retained,96);assert.equal(h.stats().cacheSize,3);
 const expectedPage=p=>Array.from({length:24},(_,j)=>{const i=p*24+j;return ['TEST','Synthétique '+String(1+Math.floor(i/2)).padStart(6,'0'),'Données de test non publiées',i%2?'Make':'Python','unknown','/flux/metiers/fiches/test/']});
 assert.deepEqual(h.view(),expectedPage(0));for(let p=1;p<4;p++){await h.go(p);assert.deepEqual(h.view(),expectedPage(p))}
 const t2=performance.now();await h.go(4);const nextMs=performance.now()-t2;
 assert.deepEqual(h.view(),expectedPage(4));assert.equal(h.stats().totalRows,1500000);assert.ok(h.stats().cachedRows<=192);assert.equal(h.stats().cacheSize,3);
 await h.go(3);assert.deepEqual(h.view(),expectedPage(3));
 console.log(JSON.stringify({syntheticOnly:true,indexed:1500000,firstWindowMs:Math.round(firstMs),fifthPageWindowMs:Math.round(nextMs),cacheShards:h.stats().cacheSize,retainedRows:h.stats().cachedRows,heapUsedMiB:Math.round(process.memoryUsage().heapUsed/1048576),rssMiB:Math.round(process.memoryUsage().rss/1048576),fetches:h.requests.length})); 
});
