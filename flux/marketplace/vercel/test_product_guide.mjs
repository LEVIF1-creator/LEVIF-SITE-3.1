import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {runInNewContext} from 'node:vm';
const html=await readFile(new URL('../produit.html',import.meta.url),'utf8');
const code=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('verifiedHistogram'));
const sku='FLUX-PY-INNOV-801D7DFFBE279AB4D60F314892C933DB32A10933A01364480E4A8B16FDD52E9C';
const product={sku,title:'Distribution',status:'fixture_tested',family:'Python',payment_enabled:false,sha256:'cf10971c268445698d50b4916daab8f9b91c2e6582a108d0bb5eefaf23aeff27'};
function el(){return {children:[],textContent:'',hidden:true,events:{},append(...a){this.children.push(...a)},addEventListener(k,f){this.events[k]=f}}}
async function render(p){
 const nodes={buy:el()};const document={getElementById:k=>nodes[k]??=el(),createElement:()=>el(),title:''};
 await runInNewContext(code,{document,location:{search:'?sku='+sku},URLSearchParams,URL,fetch:async()=>({ok:true,json:async()=>({product:p})}),Intl});
 return nodes;
}
test('exact verified archive exposes working histogram, not checkout',async()=>{
 const nodes=await render(product);
 assert.equal(nodes.example.hidden,false);assert.equal(nodes.buy.hidden,true);
 assert.match(nodes.description.textContent,/classes vides/);
 assert.equal(nodes['example-output'].textContent,'[0,10] : 2 (cumul 2) · (10,20] : 0 (cumul 2) · (20,30] : 1 (cumul 3) · >30 : 1 (cumul 4)');
 const input=nodes['example-controls'].children[0].children[1];input.value='-1';input.events.input();assert.match(nodes['example-output'].textContent,/Saisissez/);
});
test('changed checksum does not claim verified guide',async()=>{
 const nodes=await render({...product,sha256:'0'.repeat(64)});
 assert.equal(nodes.example,undefined);assert.match(nodes.description.textContent,/restent à confirmer/);
});
