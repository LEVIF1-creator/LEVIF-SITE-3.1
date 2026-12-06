(async()=>{
'use strict';
const form=document.getElementById('systeme'), card=document.getElementById('fiche');
const node=(tag,txt,cls)=>{const a=document.createElement(tag);if(txt)a.textContent=txt;if(cls)a.className=cls;return a;};
const makeLink=(text,href,kind='')=>{const a=node('a',text,kind);a.href=href;return a;};
const money=new Intl.NumberFormat('fr-FR',{style:'currency',currency:'EUR',maximumFractionDigits:2});
try{
 const res=await fetch('flux-offres.json?v=2',{redirect:'error'});if(!res.ok)throw Error('catalogue');
 const data=await res.json(), rows=data.products;
 if(!rows||Object.keys(rows).length!==39)throw Error('catalogue');
 const items=Object.entries(rows);if(items.some(([k,v])=>!/^[a-z0-9-]{1,48}$/.test(k)||typeof v.name!=='string'))throw Error('catalogue');
 form.replaceChildren(...items.map(([id,item])=>{const o=node('option',item.name+(id==='f29'?' · hors vente':''));o.value=id;return o;}));
 const requested=new URLSearchParams(location.search).get('produit');
 form.value=Object.hasOwn(rows,requested)?requested:Object.hasOwn(rows,'ping')?'ping':items[0][0];form.disabled=false;
 function update(){
   const id=form.value,r=rows[id];
   if(!r)return;
   const headline=node('h3',r.name);
   const desc=node('p',r.readiness?.outcome||'');
   const versions=node('div','','versions');
   for(const [name,v] of [['Python',r.python],['Make',r.make]]){
     const x=node('article');
     x.append(node('h3',name),node('p',v?.label||'Non renseigné','signal'));
     if(name==='Make'&&v?.demoScope)x.append(node('p',v.demoScope,'small'));
     if(name==='Make'&&v?.blueprints>0&&id!=='f29')x.append(node('p',v.blueprints+' modèle(s) de scénario dans le pack.','small'));
     versions.append(x);
   }
   card.replaceChildren(headline,desc,versions);
   if(r.readiness?.proof)card.append(node('p',r.readiness.proof,'small'));
   if(r.readiness?.limit)card.append(node('p',r.readiness.limit,'small'));
   if(id==='f29'){card.append(node('p','Prototype interne. Aucune version n’est proposée à la vente.','signal'));return;}
   if(Number.isInteger(r.testPriceCents)&&r.testPriceCents>0)card.append(node('p','Repère de prix de la licence actuelle : '+money.format(r.testPriceCents/100)+'. Tarif non définitif ; aucun paiement sur cette page.','small price-note'));
   const q=new URLSearchParams({produit:id}).toString(), group=node('div','','actions action-space');
   group.append(makeLink('Lire la fiche','/flux/index.html?'+q+'#catalog','button ghost'),
     makeLink('Demander une installation','/flux/relation-client/?'+q+'&offre=accompagne#message','button'),
     makeLink('Demander une adaptation','/flux/relation-client/?'+q+'&offre=sur-mesure#message','button ghost'));
   card.append(group);
 }
 form.addEventListener('change',update);update();
}catch{card.replaceChildren(node('p','Comparateur indisponible pour le moment. Les fiches restent consultables dans le catalogue.'));}
})();
