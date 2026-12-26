'use strict';
(()=>{
 const $=id=>document.getElementById(id);
 const norm=value=>String(value??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const words=value=>norm(value).match(/[a-z0-9]+/g)||[];
 const groups=[
  ['facture','facturation','acompte','paiement','rapprochement'],
  ['stock','inventaire','approvisionnement','reapprovisionnement','reserve'],
  ['planning','planification','agenda','creneau','ordonnancement','reservation'],
  ['client','commande','contact','relation'],
  ['devis','estimation','prestation','tarif'],
  ['qualite','controle','anomalie','conformite','verification'],
  ['application','app','interface'], ['site','vitrine','web']
 ];
 const equivalent=t=>groups.find(g=>g.some(x=>t===x||t===x+'s'))||[t];
 const matchToken=(list,t)=>equivalent(t).some(k=>list.some(w=>w===k||w===k+'s'||k===w+'s'));
 const score=(p,f)=>{
  if(f.family&&p.family!==f.family||f.job&&!FluxPublicCatalogue.codes(p).includes(f.job))return -1;
  if(f.state==='available'&&p.payment_enabled!==true)return -1;
  if(f.tier&&f.tier!=='unknown')return -1; // catalogue metadata does not establish a tier
  const title=words(p.title),details=words([p.title,p.description,p.family,...FluxPublicCatalogue.codes(p),p.sku].join(' '));
  let rank=0;
  for(const t of f.words){if(!matchToken(details,t))return -1;rank+=title.includes(t)?12:matchToken(title,t)?7:2}
  return rank;
 };
 const getModel=()=>FluxPublicCatalogue.open((path,options)=>fetch('/flux/marketplace/'+path.replace(/^\.\//,''),options));
 let modelPromise, generation=0, previousPages=[], nextCursor=null, currentIndex=0, legacyRows=[], currentFilter=null;
 const start=()=>modelPromise||(modelPromise=getModel().catch(e=>{modelPromise=null;throw e}));
 const section=$('live-catalogue'), status=$('live-status'), results=$('live-results'), prev=$('live-prev'), next=$('live-next');
 const name=(tag,value)=>{const n=document.createElement(tag);n.textContent=value;return n};
 function render(items){
  results.replaceChildren();
  for(const p of items){
   const card=name('article',''),h=name('h3',p.title);
   const technology={Web:'Site internet',Application:'Application',Python:'Logiciel Python',Make:'Automatisation Make'}[p.family]||'Solution FLUX';
   const description=name('p',typeof p.description==='string'&&p.description.trim()?p.description:'Consultez la fiche pour découvrir les fonctionnalités et les prérequis.');
   const access=name('p',p.payment_enabled===true?'Consultez les conditions d’achat sur la fiche.':'Fiche publiée · achat non ouvert');
   const a=name('a','Découvrir le produit');a.href='/flux/marketplace/produit.html?sku='+encodeURIComponent(p.sku);
   const button=name('button','Comparer');button.type='button';
   function sync(){const compare=window.FluxProductCompare;if(!compare)return;button.textContent=compare.has(p.sku)?'Retirer de ma sélection':'Comparer';button.setAttribute('aria-pressed',String(compare.has(p.sku)));button.disabled=!compare.has(p.sku)&&compare.size()>=4;}
   button.onclick=()=>{window.FluxProductCompare?.add(p);syncButtons()};
   card.append(name('small',technology+' · LEVIF'),h,description,access,a,button);results.append(card);button.dataset.compareSku=p.sku;sync();
  }
  if(!items.length)results.append(name('p','Aucun produit publié ne correspond à ces filtres. Explorez les autres pistes ou simplifiez votre recherche.'));
 }
 function syncButtons(){const compare=window.FluxProductCompare;if(!compare)return;for(const b of results.querySelectorAll('button[data-compare-sku]')){const added=compare.has(b.dataset.compareSku);b.textContent=added?'Retirer de ma sélection':'Comparer';b.setAttribute('aria-pressed',String(added));b.disabled=!added&&compare.size()>=4}}
 document.addEventListener('flux-shortlist-change',syncButtons);
 function filterFrom(values){return {family:values.tech||'',job:values.job||'',tier:values.tier||'',state:values.state||'',words:words(values.q||'').slice(0,20)}}
 function formValues(){return Object.fromEntries(['q','job','tech','tier','state'].map(id=>[id,$(id).value]))}
 function showLegacyPage(i){currentIndex=i;render(legacyRows.slice(i*12,(i+1)*12));prev.hidden=i===0;next.hidden=(i+1)*12>=legacyRows.length;status.textContent=legacyRows.length+' fiche(s) correspondante(s) · page '+(i+1)+' / '+Math.max(1,Math.ceil(legacyRows.length/12));}
 async function newPartitionPage(model,i,run){
  const found=await model.page(previousPages[i]||null,p=>score(p,currentFilter)>=0,{family:currentFilter.family,occupation:currentFilter.job,size:12});
  if(run!==generation)return;
  currentIndex=i;nextCursor=found.next;if(nextCursor)previousPages[i+1]=nextCursor;
  render(found.items);prev.hidden=i===0;next.hidden=!nextCursor;
  status.textContent=found.items.length+' fiche(s) sur cette page · '+model.count+' références au catalogue · page '+(i+1);
 }
 async function search(values){
  const run=++generation;currentFilter=filterFrom(values);previousPages=[null];nextCursor=null;currentIndex=0;legacyRows=[];
  results.replaceChildren();prev.hidden=next.hidden=true;
  const skip=['demo','unknown'].includes(currentFilter.state);
  section.hidden=skip;$('legacy-catalogue').hidden=['catalogued','available'].includes(currentFilter.state);
  if(skip)return;
  status.textContent='Recherche parmi les fiches publiées…';
  try{
   const model=await start();if(run!==generation)return;
   if(model.mode==='legacy'){
    legacyRows=model.products.map(p=>({p,score:score(p,currentFilter)})).filter(x=>x.score>=0).sort((a,b)=>b.score-a.score||a.p.title.localeCompare(b.p.title,'fr')).map(x=>x.p);
    showLegacyPage(0);
   }else await newPartitionPage(model,0,run);
  }catch{if(run===generation)status.textContent='Les fiches sont momentanément indisponibles. Vous pouvez relancer la recherche.'}
 }
 async function navigate(delta){
  const run=++generation;prev.hidden=next.hidden=true;const i=currentIndex+delta;
  try{const model=await start();if(run!==generation||i<0)return;if(model.mode==='legacy')showLegacyPage(i);else await newPartitionPage(model,i,run)}
  catch{if(run===generation)status.textContent='Page indisponible. Relancez la recherche.'}
 }
 prev.onclick=()=>navigate(-1);next.onclick=()=>navigate(1);
 $('filters').addEventListener('submit',()=>search(formValues()));
 $('reset-filters').addEventListener('click',()=>search({}));
 search(Object.fromEntries(new URLSearchParams(location.search)));
})();
