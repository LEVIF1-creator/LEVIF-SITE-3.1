(()=>{
'use strict';
const cfg=window.FLUX_RELATION_CONFIGURATION||{};
const el=id=>document.getElementById(id);
const form=el('retour'), s=el('statut'), submit=el('submit'), p=form.elements.product;
submit.disabled=false;
const query=new URLSearchParams(location.search);
const sku=query.get('produit');
if(sku&&/^[a-z0-9-]{1,64}$/i.test(sku))p.value=sku;

const emailUrl=(subject,body)=>'mailto:atelier@levif-art.fr?subject='+encodeURIComponent(subject)+'&body='+encodeURIComponent(body);
function googleSafe(raw,kind){
 try{
   const u=new URL(raw);
   if(u.protocol!=='https:'||u.port||u.username||u.password)return null;
   if(u.hostname==='g.page'&&u.pathname.length>1)return u.href;
   if(kind==='fiche'&&u.hostname==='maps.app.goo.gl'&&u.pathname.length>1)return u.href;
   if(kind==='fiche'&&['google.com','www.google.com','maps.google.com'].includes(u.hostname)&&u.pathname.startsWith('/maps/'))return u.href;
   if(kind==='avis'&&['search.google.com','www.google.com'].includes(u.hostname)&&u.pathname==='/local/writereview'&&u.searchParams.get('placeid'))return u.href;
 }catch{}
 return null;
}
for(const [id,k] of [['google-maps','fiche'],['google-avis','avis']]){
 const link=googleSafe(cfg.google?.[k],k);if(!link)continue;
 const a=el(id);a.href=link;a.rel='noopener noreferrer';a.target='_blank';a.hidden=false;
}
if(!el('google-maps').hidden||!el('google-avis').hidden){el('google').hidden=false;el('google-info').textContent='Les avis Google s’ouvrent sur Google. Ils sont distincts des retours privés adressés à FLUX.';}
for(const item of Array.isArray(cfg.temoignages)?cfg.temoignages:[]){
 if(item?.autorise!==true||typeof item.texte!=='string'||typeof item.auteur!=='string')continue;
 const a=document.createElement('article'), block=document.createElement('blockquote'), auteur=document.createElement('p');
 block.textContent=item.texte;auteur.textContent=item.auteur;a.append(block,auteur);
 if(typeof item.photo==='string'&&/^\/flux\/relation-client\/temoignages\/[a-zA-Z0-9_-]+\.(jpg|jpeg|png|webp)$/.test(item.photo)&&item.photoAutorisee===true&&typeof item.alt==='string'&&item.alt.trim()){
   const img=document.createElement('img');img.src=item.photo;img.alt=item.alt;img.loading='lazy';a.append(img);
 }
 el('liste-avis').append(a);el('temoignages').hidden=false;
}
if(!el('google').hidden||!el('temoignages').hidden){el('avis').hidden=false;document.querySelector('[data-levif-trust-nav]').hidden=false;}
const preview=cfg.depotPrive===true&&location.protocol==='https:'&&location.hostname.endsWith('.vercel.app')&&location.hostname.includes('git-');
const photo=form.elements.photo;let viewUrl='';
if(preview){
 el('champ-email').hidden=false;form.elements.email.disabled=false;el('champ-photo').hidden=false;photo.disabled=false;
 el('mode-texte').textContent='En préversion : le dépôt reste privé et n’est pas publié. Utilise uniquement des données fictives.';
 submit.textContent='Déposer le retour de test';
 photo.addEventListener('change',()=>{
   if(viewUrl)URL.revokeObjectURL(viewUrl);viewUrl='';
   const img=el('apercu');img.hidden=true;img.removeAttribute('src');photo.setCustomValidity('');s.textContent='';
   const f=photo.files[0];if(!f)return;
   if(f.size>2000000||!['image/jpeg','image/png','image/webp'].includes(f.type)){
     photo.setCustomValidity('Choisis une image JPEG, PNG ou WebP de 2 Mo maximum.');photo.reportValidity();return;
   }
   viewUrl=URL.createObjectURL(f);img.src=viewUrl;img.hidden=false;
 });
}
form.addEventListener('submit',async e=>{
 e.preventDefault(); if(!form.reportValidity())return;
 const motif=form.elements.motif.value, raw=form.elements.comment.value.trim(), prod=p.value.trim();
 if(raw.length<20){s.textContent='Ajoute quelques précisions : 20 caractères minimum.';return;}
 if(!preview){
   const lines=[motif,prod?'Produit : '+prod:'','',raw].filter((v,i)=>v||i===3);
   s.textContent='Vérifie ton brouillon dans ta messagerie, joins une image si besoin, puis envoie-le. Rien n’a été envoyé par le site.';
   location.href=emailUrl('[FLUX] '+motif+(prod?' · '+prod:''),lines.join('\n'));return;
 }
 const data=new FormData();
 data.set('comment',motif+'\n'+raw.slice(0,2000-motif.length-1));
 data.set('website',form.elements.website.value);
 if(/^[a-z0-9-]{1,64}$/.test(prod))data.set('product',prod);
 else if(prod)data.set('comment',('Produit : '+prod+'\n'+data.get('comment')).slice(0,2000));
 if(form.elements.email.value.trim())data.set('email',form.elements.email.value.trim());
 if(photo.files[0])data.set('photo',photo.files[0]);
 submit.disabled=true;s.textContent='Dépôt privé en cours…';
 try{
   const r=await fetch('/api/flux-retour',{method:'POST',body:data,credentials:'same-origin',redirect:'error'});
   const reply=await r.json();
   if(r.status===201&&reply.ok===true&&typeof reply.reference==='string'){
     s.textContent='Retour privé reçu. Référence : '+reply.reference;form.reset();photo.dispatchEvent(new Event('change'));
     s.textContent='Retour privé reçu. Référence : '+reply.reference;
   }else{s.textContent=r.status===503?'Le dépôt privé n’est pas activé. Aucun retour n’a été enregistré.':'Retour refusé. Vérifie le message et le format de la photo.';}
 }catch{s.textContent='La réception du retour n’a pas pu être confirmée.';}finally{submit.disabled=false;}
});
})();
