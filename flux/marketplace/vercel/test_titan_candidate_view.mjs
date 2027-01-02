import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {runInNewContext} from 'node:vm';
import {webcrypto,createHash} from 'node:crypto';
const reader=await readFile(new URL('../public-catalog-feed.js',import.meta.url),'utf8');
const html=await readFile(new URL('../index.html',import.meta.url),'utf8');
const code=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const status=document.getElementById("titan-status")'));
assert.ok(code);
function element(){return {children:[],value:'',textContent:'',hidden:false,events:{},append(...children){this.children.push(...children)},replaceChildren(){this.children=[]},after(...x){this.afterElements=x},addEventListener(k,f){this.events[k]=f}}}
async function render(products,{names=true}={}){
 const nodes=Object.fromEntries(['titan-status','titan-results','titan-query','titan-family','titan-occupation'].map(k=>[k,element()]));
 const document={getElementById:k=>nodes[k],createElement:()=>element()};
 const requests=[];
 const fetch=async path=>{requests.push(path);return path.endsWith('public-catalog-manifest.json')?new Response(null,{status:404}):path.endsWith('public-catalog.json')?new Response(JSON.stringify({schema:1,products})):{ok:names,json:async()=>({occupations:{D1438:'Gestion e-commerce',N1209:'Technicien logistique'}})}};
 const context={document,fetch,crypto:webcrypto,TextEncoder,TextDecoder};
 runInNewContext(reader,context);await runInNewContext(code,context);
 return {nodes,requests};
}
const p=(sku,title='Contrôle',family='Python',occupation_codes=[])=>({sku,title,family,occupation_codes,status:'fixture_tested',payment_enabled:false});
test('besoin exact searchable from description without inventing metadata',async()=>{const {nodes}=await render([{...p('FLUX-REAL-1','Stocks'),description:'Calcule les échéances'},p('FLUX-REAL-2','Stocks')]);nodes['titan-query'].value='echeances';nodes['titan-query'].events.input();assert.equal(nodes['titan-results'].children.length,1);assert.match(nodes['titan-results'].children[0].children[1].textContent,/FLUX-REAL-1/);});
test('exact factory occupation metadata connects catalogue filter without multiplying SKU',async()=>{
 const {nodes,requests}=await render([p('FLUX-1','Stock','Python',['D1438','D1438','PRIVATE']),p('FLUX-2','Panier','Python',['D1438']),p('FLUX-3','Arrivage','Python',['N1209']),p('FLUX-4','Historique'),p('FLUX-2','Duplicate','Python',['D1438'])]);
 assert.equal(requests.length,3);
 assert.equal(nodes['titan-results'].children.length,4);
 assert.deepEqual(nodes['titan-occupation'].children.map(x=>x.value),['D1438','N1209']);
 nodes['titan-occupation'].value='D1438';nodes['titan-occupation'].events.change();
 assert.equal(nodes['titan-results'].children.length,2);
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/Gestion e-commerce/);
 assert.equal(nodes['titan-results'].children[0].children[2].textContent,'Bientôt disponible');
 nodes['titan-occupation'].value='';nodes['titan-query'].value='technicien logistique';nodes['titan-query'].events.input();
 assert.equal(nodes['titan-results'].children.length,1);
});
test('exact codes remain searchable if public occupation names unavailable; historic record preserved',async()=>{
 const {nodes}=await render([p('FLUX-1','Stock','Python',['D1438']),p('FLUX-2','Historique')],{names:false});
 assert.equal(nodes['titan-results'].children.length,2);
 nodes['titan-query'].value='D1438';nodes['titan-query'].events.input();
 assert.equal(nodes['titan-results'].children.length,1);
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/D1438/);
});
test('candidate list keeps 30-row initial render and stable pagination for large fixture',async()=>{
 const {nodes,requests}=await render(Array.from({length:2200},(_,i)=>p('FLUX-'+i,'Stock')));
 assert.equal(requests.length,2);
 assert.equal(nodes['titan-results'].children.length,30);
 assert.match(nodes['titan-status'].textContent,/2200 sur 2200 références cataloguées — achats selon disponibilité/);
 nodes['titan-results'].afterElements[1].events.click();
 assert.equal(nodes['titan-results'].children.length,30);
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/FLUX-30 ·/);
 assert.match(nodes['titan-status'].textContent,/Page 2 \/ 74/);
 nodes['titan-results'].afterElements[0].events.click();
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/FLUX-0 ·/);
 nodes['titan-query'].value='FLUX-2199';nodes['titan-query'].events.input();
 assert.equal(nodes['titan-results'].children.length,1);
});

test('partitioned real reader pages exact SKUs and refuses corrupted shard',async()=>{
 const sha=b=>createHash('sha256').update(b).digest('hex');
 const rows=Array.from({length:80},(_,i)=>p('FLUX-REAL-'+i,'Stock '+i,'Python',['D1438']));
 const groups={};for(const row of rows)(groups[sha(row.sku).slice(0,1)]??=[]).push(row);
 const bodies={},shards={};
 for(const [key,items] of Object.entries(groups)){
  const file='public-catalog-parts/'+key+'.json',body=JSON.stringify({schema:1,products:items});bodies[file]=body;
  shards[key]={file,count:items.length,bytes:Buffer.byteLength(body),sha256:sha(body),codes:['D1438'],families:['Python']};
 }
 const manifest={schema:2,split:[],count:rows.length,shards};
 let corrupted=false;const calls=[];
 const fetch=async path=>{calls.push(path);if(path.endsWith('manifest.json'))return new Response(JSON.stringify(manifest));return new Response(corrupted?'corrupt':bodies[path.slice(2)])};
 const context={fetch,crypto:webcrypto,TextEncoder,TextDecoder};runInNewContext(reader,context);
 const model=await context.FluxPublicCatalogue.open();assert.equal(model.count,80);
 const first=await model.page(null,()=>true,{occupation:'D1438'});assert.equal(first.items.length,30);
 const second=await model.page(first.next,()=>true,{occupation:'D1438'});assert.equal(second.items.length,30);
 const third=await model.page(second.next,()=>true,{occupation:'D1438'});assert.equal(third.items.length,20);assert.equal(third.next,null);
 assert.equal(new Set([...first.items,...second.items,...third.items].map(x=>x.sku)).size,80);
 const selected=await model.find(rows[41].sku);assert.equal(selected.sku,rows[41].sku);
 const before=calls.length,empty=await model.page(null,()=>true,{occupation:'N1209'});assert.equal(empty.items.length,0);assert.equal(calls.length,before);
 corrupted=true;const bad=await context.FluxPublicCatalogue.open();await assert.rejects(bad.find(rows[41].sku));
});

test('partitioned marketplace keeps one visible page and supports back/next',async()=>{
 const sha=b=>createHash('sha256').update(b).digest('hex');
 const rows=Array.from({length:50},(_,i)=>p('FLUX-SEG-'+i,'Stock '+i,'Python',['D1438']));
 const groups={};for(const row of rows)(groups[sha(row.sku).slice(0,1)]??=[]).push(row);
 const bodies={},shards={};for(const [key,items] of Object.entries(groups)){
  const file='public-catalog-parts/'+key+'.json',body=JSON.stringify({schema:1,products:items});bodies[file]=body;
  shards[key]={file,count:items.length,bytes:Buffer.byteLength(body),sha256:sha(body),codes:['D1438'],families:['Python']};
 }
 const manifest={schema:2,split:[],count:50,shards};
 const nodes=Object.fromEntries(['titan-status','titan-results','titan-query','titan-family','titan-occupation'].map(k=>[k,element()]));
 const document={getElementById:k=>nodes[k],createElement:()=>element()};
 const fetch=async path=>path.endsWith('manifest.json')?new Response(JSON.stringify(manifest)):path.includes('public-index')?{ok:true,json:async()=>({occupations:{D1438:'Gestion e-commerce'}})}:new Response(bodies[path.slice(2)]);
 const context={document,fetch,crypto:webcrypto,TextEncoder,TextDecoder};
 runInNewContext(reader,context);await runInNewContext(code,context);
 assert.equal(nodes['titan-results'].children.length,30);
 assert.match(nodes['titan-status'].textContent,/50 références cataloguées/);
 // The handlers start an async read; wait only for the actual status update.
 const waitPage=async n=>{for(let i=0;i<200;i++){if(nodes['titan-status'].textContent.includes('page '+n+' —'))return;await new Promise(r=>setTimeout(r,5))}throw Error('page timeout')};
 nodes['titan-results'].afterElements[1].events.click();await waitPage(2);assert.equal(nodes['titan-results'].children.length,20);
 nodes['titan-results'].afterElements[0].events.click();await waitPage(1);assert.equal(nodes['titan-results'].children.length,30);
 nodes['titan-query'].value='FLUX-SEG-49';await nodes['titan-query'].events.input();assert.equal(nodes['titan-results'].children.length,1);
});
