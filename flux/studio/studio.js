'use strict';
const $=id=>document.getElementById(id);
let products=[],matches=[],shown=0,selected=new Set(),loaded=false;
const norm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const topics={
 stock:{query:'stock',label:'Stocks et inventaires',words:['stock','inventory','inventaire']},
 invoice:{query:'facture',label:'Factures et suivi financier',words:['invoice','facture','facturation']},
 appointment:{query:'planning',label:'Rendez-vous et planning',words:['appointment','schedule','planning','rendez-vous','agenda']},
 backup:{query:'sauvegarde',label:'Sauvegardes et fichiers',words:['backup','sauvegarde','restauration']}
};
const aliases=Object.fromEntries(Object.values(topics).flatMap(topic=>topic.words.map(word=>[word,topic.words])));
const label=p=>p.payment_enabled===true?'Consulter la fiche':'Bientôt disponible';
function el(tag,text){const n=document.createElement(tag);n.textContent=text;return n}
function updateButtons(){
 for(const b of $('results').querySelectorAll('button[data-compare-sku]')){
  const active=selected.has(b.dataset.compareSku);
  b.textContent=active?'Retirer du comparateur':'Comparer';
  b.setAttribute('aria-pressed',String(active));
 }
 $('compare-count').textContent=selected.size+' / 2 références sélectionnées';
 $('compare-jump').hidden=selected.size===0;
 $('compare-clear').hidden=selected.size===0;
}
function toggle(p,fromComparison=false){
 const active=selected.has(p.sku);
 if(active)selected.delete(p.sku);
 else if(selected.size<2)selected.add(p.sku);
 else{$('comp-status').textContent='Deux références sont déjà sélectionnées. Retirez-en une dans le comparateur.';return}
 $('comp-status').textContent=active?p.title+' : référence retirée.':p.title+' : référence sélectionnée.';
 renderCompare();updateButtons();
 if(fromComparison){
  const next=$('comparison').querySelector('button')||$('compare-heading');
  next.focus();
 }
}
function card(p,compare){
 const n=el('article','');n.className='item';
 n.append(el('h3',p.title),el('p',p.family+' · '+label(p)),el('p',p.sku),el('p',p.payment_enabled===true?'Consulter la fiche pour la disponibilité':'Paiement non ouvert selon le catalogue'));
 const a=el('a','Consulter la fiche');a.href='/flux/marketplace/produit.html?sku='+encodeURIComponent(p.sku);n.append(a);
 if(compare){
  n.append(el('p','Tarif et prérequis : voir la fiche'));
  const b=el('button','Retirer');b.type='button';b.setAttribute('aria-label','Retirer '+p.title+' du comparateur');b.onclick=()=>toggle(p,true);n.append(b);
 }else{
  const b=el('button',selected.has(p.sku)?'Retirer du comparateur':'Comparer');b.type='button';b.dataset.compareSku=p.sku;b.setAttribute('aria-pressed',String(selected.has(p.sku)));b.onclick=()=>toggle(p);n.append(document.createElement('br'),b);
 }
 return n;
}
function renderCompare(){
 const cards=[...selected].map(sku=>products.find(p=>p.sku===sku)).filter(Boolean).map(p=>card(p,true));
 $('comparison').replaceChildren(...cards);
 $('compare-empty').hidden=cards.length!==0;
}
function next(){
 const batch=matches.slice(shown,shown+12);$('results').append(...batch.map(p=>card(p,false)));shown+=batch.length;$('more').hidden=shown>=matches.length;
}
function search(){
 if(!loaded)return;
 const q=norm($('query').value).trim().split(/\s+/).filter(Boolean);
 const family=$('family').value;
 matches=products.filter(p=>(!family||p.family===family)&&(!q.length||q.some(t=>(aliases[t]||[t]).some(k=>norm(p.title+' '+p.sku).includes(k)))));
 shown=0;$('results').replaceChildren();$('status').textContent=matches.length+' référence(s) dans le flux TITAN publié.';next();updateButtons();
}
$('search').onsubmit=e=>{e.preventDefault();search()};
$('more').onclick=next;
$('compare-clear').onclick=()=>{
 selected.clear();renderCompare();updateButtons();$('comp-status').textContent='Comparateur vidé.';$('compare-heading').focus();
};
$('diagnose').onsubmit=e=>{
 e.preventDefault();
 const values=[...e.target.querySelectorAll('input:checked')].map(x=>x.value).filter(x=>Object.hasOwn(topics,x));
 $('diagnosis').textContent=values.length?'Pistes à examiner : '+values.map(x=>topics[x].label.toLocaleLowerCase('fr-FR')).join(', ')+'. Vérifiez les fiches et les prérequis.':'Sélectionnez au moins une tâche.';
 if(values.length){
  $('query').value=values.map(x=>topics[x].query).join(' ');
  $('family').value='';search();$('finder').scrollIntoView();$('query').focus({preventScroll:true});
 }
};
$('demo').onsubmit=e=>{e.preventDefault();const a=$('stock').valueAsNumber,b=$('threshold').valueAsNumber;$('demoResult').textContent=a<b?'Alerte : '+(b-a)+' unités manquantes pour atteindre le seuil.':'Stock au seuil ou au-dessus.'};
$('roi').onsubmit=e=>{e.preventDefault();const h=$('minutes').valueAsNumber*$('frequency').valueAsNumber/60;const fmt=n=>n.toLocaleString('fr-FR',{maximumFractionDigits:2});$('roiResult').textContent=fmt(h)+' h/semaine · '+fmt(h*$('rate').valueAsNumber)+' € de valeur théorique/semaine.'};
fetch('/flux/marketplace/public-catalog.json').then(r=>{if(!r.ok)throw Error();return r.json()}).then(data=>{
 if(!Array.isArray(data.products))throw Error();
 products=data.products.filter(p=>p&&typeof p.sku==='string'&&typeof p.title==='string');
 loaded=true;$('quality').textContent=products.length+' références consultables · '+products.filter(p=>p.payment_enabled===true).length+' offres ouvertes à l’achat.';search();
}).catch(()=>{$('status').textContent='Catalogue momentanément indisponible. Utilisez la recherche avancée.';$('quality').textContent='Statuts indisponibles.'});
