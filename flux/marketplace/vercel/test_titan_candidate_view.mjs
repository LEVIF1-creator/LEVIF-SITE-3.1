import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {runInNewContext} from 'node:vm';
const html=await readFile(new URL('../index.html',import.meta.url),'utf8');
const code=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const status=document.getElementById("titan-status")'));
assert.ok(code);
function element(){return {children:[],value:'',textContent:'',hidden:false,events:{},append(...children){this.children.push(...children)},replaceChildren(){this.children=[]},after(...x){this.afterElements=x},addEventListener(k,f){this.events[k]=f}}}
async function render(products,{names=true}={}){
 const nodes=Object.fromEntries(['titan-status','titan-results','titan-query','titan-family','titan-occupation'].map(k=>[k,element()]));
 const document={getElementById:k=>nodes[k],createElement:()=>element()};
 const requests=[];
 const fetch=async path=>{requests.push(path);return path.endsWith('public-catalog.json')?{ok:true,json:async()=>({schema:1,products})}:{ok:names,json:async()=>({occupations:{D1438:'Gestion e-commerce',N1209:'Technicien logistique'}})}};
 await runInNewContext(code,{document,fetch});
 return {nodes,requests};
}
const p=(sku,title='Contrôle',family='Python',occupation_codes=[])=>({sku,title,family,occupation_codes,status:'fixture_tested',payment_enabled:false});
test('exact factory occupation metadata connects catalogue filter without multiplying SKU',async()=>{
 const {nodes,requests}=await render([p('FLUX-1','Stock','Python',['D1438','D1438','PRIVATE']),p('FLUX-2','Panier','Python',['D1438']),p('FLUX-3','Arrivage','Python',['N1209']),p('FLUX-4','Historique'),p('FLUX-2','Duplicate','Python',['D1438'])]);
 assert.equal(requests.length,2);
 assert.equal(nodes['titan-results'].children.length,4);
 assert.deepEqual(nodes['titan-occupation'].children.map(x=>x.value),['D1438','N1209']);
 nodes['titan-occupation'].value='D1438';nodes['titan-occupation'].events.change();
 assert.equal(nodes['titan-results'].children.length,2);
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/Gestion e-commerce/);
 assert.match(nodes['titan-results'].children[0].children[2].textContent,/vente non confirmées/);
 nodes['titan-occupation'].value='';nodes['titan-query'].value='technicien logistique';nodes['titan-query'].events.change();
 assert.equal(nodes['titan-results'].children.length,1);
});
test('exact codes remain searchable if public occupation names unavailable; historic record preserved',async()=>{
 const {nodes}=await render([p('FLUX-1','Stock','Python',['D1438']),p('FLUX-2','Historique')],{names:false});
 assert.equal(nodes['titan-results'].children.length,2);
 nodes['titan-query'].value='D1438';nodes['titan-query'].events.change();
 assert.equal(nodes['titan-results'].children.length,1);
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/D1438/);
});
test('candidate list keeps 30-row initial render and stable pagination for large fixture',async()=>{
 const {nodes,requests}=await render(Array.from({length:2200},(_,i)=>p('FLUX-'+i,'Stock')));
 assert.equal(requests.length,1);
 assert.equal(nodes['titan-results'].children.length,30);
 assert.match(nodes['titan-status'].textContent,/2200 sur 2200 références candidates/);
 nodes['titan-results'].afterElements[1].events.click();
 assert.equal(nodes['titan-results'].children.length,30);
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/FLUX-30 ·/);
 assert.match(nodes['titan-status'].textContent,/Page 2 \/ 74/);
 nodes['titan-results'].afterElements[0].events.click();
 assert.match(nodes['titan-results'].children[0].children[1].textContent,/FLUX-0 ·/);
 nodes['titan-query'].value='FLUX-2199';nodes['titan-query'].events.change();
 assert.equal(nodes['titan-results'].children.length,1);
});
