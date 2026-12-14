'use strict';
const cards=[...document.querySelectorAll('article[data-code]')], input=document.getElementById('recherche'), ui=document.getElementById('etat'), more=document.getElementById('suite');
const norm=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toLowerCase();
let limit=24;
function render() {
  const tokens=norm(input.value).split(/\s+/).filter(Boolean);
  let count=0;
  for(const card of cards){
    const text=norm(card.dataset.code+' '+card.dataset.nom);
    const yes=tokens.every(t=>text.includes(t));
    card.hidden=!yes || ++count>limit;
  }
  ui.textContent=count ? Math.min(limit,count)+' sur '+count+' packs affichés' : 'Aucun pack vérifié dans ce rayon pour cette recherche.';
  more.hidden=count<=limit;
}
const mem=new Map();
async function detail(card,d){
  const n=d.dataset.lot, zone=d.querySelector('.controles');
  if(!d.open||d.dataset.ready||zone.dataset.loading)return;
  zone.dataset.loading='1'; zone.textContent='Chargement…';
  try{
    if(!mem.has(n)){
      const pp=fetch('./donnees/lot-'+n+'.json').then(r=>{if(!r.ok)throw Error('réponse indisponible');return r.json();});
      mem.set(n,pp);pp.catch(()=>mem.delete(n));
    }
    const rows=(await mem.get(n))[card.dataset.code];
    if(!Array.isArray(rows))throw Error('fiche absente');
    const list=document.createElement('ol');
    for(const [id,title,benefit] of rows){
      const li=document.createElement('li'), sub=document.createElement('span');
      li.textContent=title;sub.textContent=id+' · '+benefit;li.append(sub);list.append(li);
    }
    zone.replaceChildren(list);d.dataset.ready='1';
  }catch{zone.textContent='Liste indisponible. Fermez puis rouvrez pour réessayer.';}
  finally{delete zone.dataset.loading;}
}
cards.forEach(card=>{const d=card.querySelector('details');d.addEventListener('toggle',()=>detail(card,d));});
input.addEventListener('input',()=>{limit=24;render();});
more.addEventListener('click',()=>{limit+=24;render();});
document.getElementById('barre').hidden=false;render();
