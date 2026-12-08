/* LEVIF · Atelier 104 — no accounts, network form or localStorage. */
(function (global) {
"use strict";
const legalHint="Ajoute ton identité, ton hébergeur et tes informations de contact selon ta situation.";
const uid="levif-site-atelier";
const str=(v,n)=>String(v??"").trim().slice(0,n);
function linkURL(v){
 if(!v)return "";
 if(/[\s\u0000-\u001f\u007f\\]/.test(v)||v.length>1000)return null;
 try{const u=new URL(v);return u.protocol==="https:"&&u.hostname&&u.username===""&&u.password===""?u.href:null;}catch{return null;}
}
function contactValues(raw){
 const email=str(raw.email,144), phone=str(raw.phone,52), clean=phone.replace(/[ .()\-]/g,"");
 if(email&&!/^[A-Z0-9._+\-]+@[A-Z0-9\-]+(?:\.[A-Z0-9\-]+)+$/i.test(email))return {error:"Saisis une adresse e-mail simple et valide."};
 if(phone&&!/^\+?[0-9]{6,16}$/.test(clean))return {error:"Saisis un numéro valide (6 à 16 chiffres, indicatif facultatif)."};
 return {email,phone,tel:clean};
}
function normalized(raw){
 const brand=str(raw.brand,85), headline=str(raw.headline,125), intro=str(raw.intro,370), city=str(raw.city,72), legal=str(raw.legal,1100), cta=str(raw.cta,48)||"Nous contacter";
 const accent=str(raw.accent,7);
 if(!brand||!headline||!intro)return {error:"Renseigne ton nom, ton titre et ton introduction."};
 const contacts=contactValues(raw);
 if(contacts.error)return contacts;
 if(!contacts.email&&!contacts.tel)return {error:"Indique au moins un e-mail ou un téléphone pour un bouton de contact qui fonctionne."};
 if(accent&&!/^#[0-9a-f]{6}$/i.test(accent))return {error:"La couleur doit être au format #RRGGBB."};
 if(raw.index&&!legal)return {error:"Complète les mentions avant d’autoriser l’indexation."};
 const cards=[];
 for(const a of raw.cards||[]){
  const title=str(a.title,83), desc=str(a.desc,370), url=str(a.url,1000), safe=linkURL(url);
  if(url&&!safe)return {error:"Pour les liens de carte, utilise une adresse HTTPS sans identifiants."};
  if((desc||url)&&!title)return {error:"Ajoute un titre pour chaque bloc renseigné."};
  cards.push({title,desc,url:safe,featured:!!(desc||url)});
 }
 return {brand,headline,intro,city,legal,cta,accent,index:!!raw.index,cards,...contacts};
}
const DRAFT_FORMAT="levif-atelier-brouillon";
const DRAFT_VERSION=1;
const DRAFT_BYTES=32768;
const DRAFT_FIELDS={brand:85,headline:125,intro:370,city:72,email:144,phone:52,cta:48,accent:7,legal:1100};
const CARD_FIELDS={title:83,desc:370,url:1000};
function modelFromPath(path,family){
 if(typeof path!=="string")return null;
 const f=/^\/flux\/sites\/sites\/([0-9]{3}-[a-z0-9-]{1,93})(?:\/(?:index\.html)?)?$/.exec(path);
 const y=/^\/yossi\/sites\/([a-z0-9-]{1,96})(?:\/(?:index\.html)?)?$/.exec(path);
 if(family==="flux"&&f)return {family:"flux",id:f[1]};
 if(family==="yossi"&&y)return {family:"yossi",id:y[1]};
 return null;
}
function exactKeys(v,keys){
 return !!v&&typeof v==="object"&&!Array.isArray(v)&&
   Object.keys(v).length===keys.length&&keys.every(k=>Object.prototype.hasOwnProperty.call(v,k));
}
function draftText(v,limit){
 // Newlines/tabs are valid in unfinished copy; reject controls and isolated surrogates.
 if(typeof v!=="string"||v.length>limit||/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\ud800-\udfff]/u.test(v)){
  throw new Error("Un champ du brouillon est trop long ou invalide.");
 }
 return v;
}
function assertModel(model){
 if(!exactKeys(model,["family","id"])||!(model.family==="flux"||model.family==="yossi")||
   typeof model.id!=="string"||!/^[a-z0-9-]{1,96}$/.test(model.id)){
  throw new Error("Le modèle d’origine du fichier n’est pas reconnu.");
 }
}
function draftData(value,nCards){
 if(!exactKeys(value,[...Object.keys(DRAFT_FIELDS),"index","cards"])||typeof value.index!=="boolean"||
   !Number.isSafeInteger(nCards)||nCards<0||nCards>20||!Array.isArray(value.cards)||value.cards.length!==nCards){
  throw new Error("La structure du brouillon est invalide pour ce modèle.");
 }
 const r={};
 for(const k of Object.keys(DRAFT_FIELDS))r[k]=draftText(value[k],DRAFT_FIELDS[k]);
 r.index=value.index;
 r.cards=value.cards.map(card=>{
  if(!exactKeys(card,Object.keys(CARD_FIELDS)))throw new Error("Un bloc du brouillon est invalide.");
  const clean={};for(const k of Object.keys(CARD_FIELDS))clean[k]=draftText(card[k],CARD_FIELDS[k]);return clean;
 });
 return r;
}
function sizeOK(text){
 if(typeof text!=="string"||text.length>DRAFT_BYTES||new TextEncoder().encode(text).length>DRAFT_BYTES)
  throw new Error("Brouillon trop volumineux : limite de 32 Kio.");
}
function encodeDraft(model,values,nCards){
 assertModel(model);
 const draft={format:DRAFT_FORMAT,version:DRAFT_VERSION,model:{family:model.family,id:model.id},fields:draftData(values,nCards)};
 const text=JSON.stringify(draft,null,2);
 sizeOK(text);
 return text;
}
function decodeDraft(text,model,nCards){
 assertModel(model);sizeOK(text);
 let d;
 try{d=JSON.parse(text.replace(/^\uFEFF/,""));}catch{throw new Error("Ce fichier n’est pas un brouillon JSON lisible.");}
 if(!exactKeys(d,["format","version","model","fields"])||d.format!==DRAFT_FORMAT||d.version!==DRAFT_VERSION)
  throw new Error("Ce fichier n’est pas un brouillon Atelier compatible.");
 assertModel(d.model);
 if(d.model.family!==model.family||d.model.id!==model.id)
  throw new Error("Brouillon prévu pour un autre modèle : "+d.model.id+". Ouvre d’abord ce modèle.");
 return draftData(d.fields,nCards);
}
function element(doc,tag,txt,classes){
 const e=doc.createElement(tag);
 if(txt!==undefined)e.textContent=txt;
 if(classes)e.className=classes;
 return e;
}
function replace(node,txt){if(node)node.textContent=txt;}
function appendLink(doc,parent,label,href){
 const a=element(doc,"a",label,"btn");a.setAttribute("href",href);if(href.startsWith("https:"))a.rel="noopener noreferrer";parent.append(a);return a;
}
// Static site contact assistant: opens a draft only; nothing is sent by this site.
const YOSSI_BRIEFS={
 "bio-liens":["Prise de contact","Motif de la prise de contact","Lien vers ton profil ou projet","Date souhaitée"],
 "kit-media":["Partenariat","Marque et campagne","Formats souhaités","Calendrier","Budget indicatif (facultatif)"],
 "lancement-serie":["Projet autour de la série","Sujet ou épisode","Idée de contribution","Date souhaitée"],
 "portfolio-video":["Projet vidéo","Objectif et livrables","Format, durée et diffusion","Date souhaitée","Budget indicatif (facultatif)"]
};
function contactBriefs(v,family,modelId){
 if(!v.email)return [];
 const make=(label,subject,lines)=>{
  const body=["Bonjour,","","Je vous contacte pour "+v.brand+".","",...lines,"","Merci !"].join("\r\n");
  return {label,href:"mailto:"+v.email+"?subject="+encodeURIComponent(subject)+"&body="+encodeURIComponent(body)};
 };
 if(family==="yossi"){
  const [subject,...fields]=Object.prototype.hasOwnProperty.call(YOSSI_BRIEFS,modelId)?YOSSI_BRIEFS[modelId]:["Collaboration","Projet","Format et délai"];
  return [make("Préparer un brief",subject,fields.map(field=>field+" : "))];
 }
 const topics=[...new Set(v.cards.map(card=>card.title?.trim()).filter(Boolean))].slice(0,5);
 return (topics.length?topics:["Demande de renseignements"]).map(topic=>make(topic,"Demande : "+topic.replace(/[\r\n]+/g," "),[
  "Service : "+topic.replace(/[\r\n]+/g," "),"Ville ou secteur : ","Besoin ou projet : ","Délai souhaité : "
 ]));
}
function exportPage(snapshot,raw,family,yossiCSS,modelId){
 const v=normalized(raw);if(v.error)throw new Error(v.error);
 const d=new DOMParser().parseFromString(snapshot,"text/html");
 // Keep the visual template; omit draft placeholders, embedded scripts and Atelier UI.
 for(const n of d.querySelectorAll("script,base,[data-atelier-only],link[data-atelier-only],meta[http-equiv='refresh'],link[rel='canonical']"))n.remove();
 d.documentElement.removeAttribute("data-atelier");
 d.title=v.brand+(v.city?" · "+v.city:"");
 const meta=(key,val,which="name")=>{
  let m=d.head.querySelector("meta["+which+"='"+key+"']");
  if(!m){m=element(d,"meta");m.setAttribute(which,key);d.head.append(m);}
  m.content=val;
 };
 meta("description",v.intro);meta("og:title",d.title,"property");meta("og:description",v.intro,"property");
 meta("robots",v.index?"index,follow":"noindex,nofollow");
 if(v.accent)(family==="yossi"?d.body:d.documentElement).style.setProperty("--accent",v.accent);
 replace(d.querySelector(".brand"),v.brand);replace(d.querySelector(".hero h1"),v.headline);
 replace(d.querySelector(family==="yossi"?".hero .lead":".hero p"),v.intro);
 const hero=d.querySelector(".hero");
 if(v.city&&hero){const p=element(d,"p",v.city,family==="yossi"?"over":"");const before=hero.querySelector(".btn");if(before&&before.parentElement.tagName==="P"){before.parentElement.before(p);}
 else if(before){before.before(p);} }
 const main=d.querySelector("main");const footer=d.querySelector("footer");
 if(family==="yossi"){
  const l=d.querySelector("link[href='/yossi/sites/modeles.css']");
  if(!yossiCSS)throw new Error("La feuille de styles du modèle n’est pas disponible.");
  if(l){const style=element(d,"style",yossiCSS);l.replaceWith(style);}
  const brand=d.querySelector("header a.brand");if(brand)brand.setAttribute("href","#contenu");
  for(const a of d.querySelectorAll("header .bar a:not(.brand),header.bar a:not(.brand),footer a"))a.remove();
  for(const n of d.querySelectorAll(".samples>.over,.samples>.note"))n.remove();
  replace(d.querySelector(".hero .over"),"CRÉATION & COLLABORATIONS");
  replace(d.querySelector(".signal span"),v.brand);replace(d.querySelector(".signal strong"),[...v.brand.replace(/[^\p{L}\p{N}]+/gu,"")].slice(0,2).join("").toUpperCase()||"★");
  const sig=d.querySelector(".signal span:last-child");replace(sig,v.city||"PORTFOLIO");
 } else {
  for(const n of d.querySelectorAll("#avis,#faq"))n.remove();
  const skip=d.querySelector("a.sr");replace(skip,"Aller au contact");
 }
 const cardNodes=[...d.querySelectorAll(family==="yossi"?".samples .card":"#services li")];
 cardNodes.forEach((card,i)=>{
  const row=v.cards[i]||{};
  if(!row.title||(family==="yossi"&&!row.featured)){card.remove();return;}
  replace(card.querySelector("h3"),row.title);
  const p=card.querySelector("p");if(row.desc)replace(p,row.desc);else p?.remove();
  if(row.url)appendLink(d,card,family==="yossi"?"Découvrir":"En savoir plus",row.url);
 });
 if(!d.querySelector(family==="yossi"?".samples .card":"#services li"))d.querySelector(family==="yossi"?".samples":"#services")?.remove();
 let contact=d.querySelector("#contact");
 if(!contact){contact=element(d,"section",undefined,family==="yossi"?"samples":"");contact.id="contact";main.append(contact);}
 const wrapper=family==="yossi"?contact:element(d,"div",undefined,"wrap");
 contact.replaceChildren();
 const heading=element(d,"h2","Contact");heading.id="contact-titre";contact.setAttribute("aria-labelledby","contact-titre");
 wrapper.append(heading);
 if(v.email){const p=element(d,"p");appendLink(d,p,"Écrire à "+v.brand,"mailto:"+v.email);wrapper.append(p);}
 if(v.phone){const p=element(d,"p");appendLink(d,p,"Appeler le "+v.phone,"tel:"+v.tel);wrapper.append(p);}
 if(modelId&&v.email){
  const details=element(d,"details",undefined,"levif-contact-brief");
  details.append(element(d,"summary",family==="yossi"?"Préparer une collaboration":"Préparer une demande par service"));
  details.append(element(d,"p","Choisis un sujet pour ouvrir un brouillon dans ton application e-mail. Rien n’est envoyé automatiquement."));
  const list=element(d,"ul");
  for(const entry of contactBriefs(v,family,modelId)){
   const li=element(d,"li");const a=element(d,"a",entry.label);a.setAttribute("href",entry.href);li.append(a);list.append(li);
  }
  details.append(list);wrapper.append(details);
  d.head.append(element(d,"style",`
.levif-contact-brief{margin-block:1.4rem 0;padding:1rem clamp(.8rem,3vw,1.35rem);border:1px solid currentColor;border-radius:1rem;max-width:48rem}
.levif-contact-brief summary{font-weight:750;cursor:pointer;min-height:44px;align-content:center}
.levif-contact-brief p{margin-block:.45rem .8rem}
.levif-contact-brief ul{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr));gap:.5rem;list-style:none;padding:0;margin:0}
.levif-contact-brief a{display:flex;align-items:center;min-height:44px;padding:.35rem .65rem;border:1px solid currentColor;border-radius:.65rem;overflow-wrap:anywhere;text-decoration:underline}
.levif-contact-brief a:focus-visible,.levif-contact-brief summary:focus-visible{outline:2px solid currentColor;outline-offset:3px}
`));
 }
 if(wrapper!==contact)contact.append(wrapper);
 const heroLink=d.querySelector(".hero .btn");
 if(heroLink){heroLink.setAttribute("href","#contact");replace(heroLink,v.cta);}
 if(footer){
  const inner=family==="yossi"?footer:element(d,"div",undefined,"wrap");
  footer.replaceChildren();
  inner.append(element(d,"p",v.brand+(v.city?" · "+v.city:"")));
  if(v.legal){const notice=element(d,"p",v.legal);notice.id="mentions";inner.append(notice);}
  if(inner!==footer)footer.append(inner);
 }
 for(const a of d.querySelectorAll("a[href^='#']")){
  const id=a.getAttribute("href").slice(1);
  if(id&&!d.getElementById(id))a.remove();
 }
 return "<!doctype html>\n"+d.documentElement.outerHTML;
}
function init(doc){
 const family=doc.documentElement.dataset.atelier;
 if(!family||doc.getElementById(uid))return;
 const yossiCSS=YOSSI_STYLE;
 const snapshot=doc.documentElement.outerHTML;
 const model=modelFromPath(global.location?.pathname,family);
 const cards=[...doc.querySelectorAll(family==="yossi"?".samples .card":"#services li")];
 const initialCards=cards.map(n=>({title:n.querySelector("h3")?.textContent?.trim()||"",desc:"",url:""}));
 const e=(tag,txt,classes)=>element(doc,tag,txt,classes);
 const headTitle=doc.querySelector(".hero h1")?.textContent?.trim()||"";
 const toggle=e("button","Personnaliser ce modèle","la-launch");toggle.type="button";toggle.dataset.atelierOnly="";
 const panel=e("dialog",undefined,"la-modal");panel.dataset.atelierOnly="";panel.id=uid;panel.setAttribute("aria-labelledby",uid+"-title");
 const bar=e("header",undefined,"la-bar");const heading=e("div");
 heading.append(e("span","LEVIF / ATELIER LOCAL","la-kicker"),e("h2","Personnalise ton site"));heading.lastElementChild.id=uid+"-title";
 const close=e("button","Fermer","la-secondary");close.type="button";bar.append(heading,close);panel.append(bar);
 const wrap=e("div",undefined,"la-content");
 wrap.append(e("p","Remplis tes textes, vérifie l’aperçu, puis télécharge ton HTML. Tes saisies restent dans cet onglet : aucune collecte et aucun compte requis.","la-intro"));
 const form=e("form",undefined,"la-form");form.noValidate=true;
 const refs={};
 const mk=(parent,name,label,opts={})=>{
  const r=e("label",undefined,opts.full?"la-field la-span":"la-field");r.append(e("span",label));
  const field=e(opts.multi?"textarea":"input");
  if(!opts.multi)field.type=opts.type||"text";else field.rows=opts.rows||2;
  field.maxLength=opts.size||200;field.autocomplete="off";
  if(opts.value!==undefined)field.value=opts.value;if(opts.ph)field.placeholder=opts.ph;
  if(opts.required)field.required=true;
  r.append(field);if(opts.help)r.append(e("small",opts.help));parent.append(r);refs[name]=field;return field;
 };
 mk(form,"brand",family==="yossi"?"Nom du créateur ou studio *":"Nom de l’entreprise *",{size:85,required:true,ph:family==="yossi"?"Studio Nova":"Atelier Martin"});
 mk(form,"city","Ville / zone / signature (facultatif)",{size:72,ph:family==="yossi"?"Créateur indépendant":"Guéret et alentours"});
 mk(form,"headline","Titre principal *",{size:125,required:true,full:true,value:family==="yossi"?"":headTitle});
 mk(form,"intro","Présentation *",{size:370,multi:true,full:true,required:true,ph:"Présente en deux phrases ce que tu proposes et à qui."});
 mk(form,"email","E-mail de contact",{size:144,type:"email",ph:"contact@exemple.fr"});
 mk(form,"phone","Téléphone de contact",{size:52,type:"tel",ph:"+33 6 00 00 00 00"});
 mk(form,"cta","Texte du bouton",{size:48,ph:family==="yossi"?"Me contacter":"Demander un devis"});
 mk(form,"accent","Couleur accent (facultatif)",{size:7,ph:"#285981",help:"Format hexadécimal. Vérifie le contraste dans l’aperçu."});
 if(cards.length){
  const det=e("details",undefined,"la-span la-disclosure");
  det.append(e("summary",family==="yossi"?"Personnaliser les cartes contenu":"Personnaliser les services"));
  det.append(e("p",family==="yossi"?"Ajoute le titre, une description ou un lien HTTPS par carte. Les cartes non complétées ne seront pas exportées.":"Les intitulés du métier sont repris. Enlève un intitulé pour retirer un service. Les textes de remplissage ne sont pas exportés."));
  cards.forEach((card,i)=>{
   const fs=e("fieldset",undefined,"la-card-fields");fs.append(e("legend","Bloc "+(i+1)));
   mk(fs,"card-title"+i,"Intitulé",{size:83,value:initialCards[i].title});
   mk(fs,"card-url"+i,"Lien HTTPS (facultatif)",{size:1000,ph:"https://…",type:"url"});
   mk(fs,"card-desc"+i,"Description",{size:370,multi:true,full:true});det.append(fs);
  });form.append(det);
 }
 mk(form,"legal","Mentions (facultatif pour la démo)",{size:1100,multi:true,full:true,help:legalHint});
 const ck=e("label",undefined,"la-span la-check"),ix=e("input");ix.type="checkbox";
 ck.append(ix,e("span","Autoriser l’indexation après mes vérifications"));form.append(ck);
 const status=e("p",undefined,"la-status la-span");status.setAttribute("role","status");status.setAttribute("aria-live","polite");form.append(status);
 const actions=e("div",undefined,"la-actions la-span");
 const preview=e("button","Afficher l’aperçu","la-secondary");preview.type="button";
 const download=e("button","Télécharger le HTML","la-primary");download.type="submit";
 actions.append(preview,download);form.append(actions);
 let bindDraft=()=>{};
 if(model){
  const drafting=e("details",undefined,"la-span la-disclosure la-drafts");
  drafting.append(e("summary","Brouillon : sauvegarder ou reprendre"));
  drafting.append(e("p","Télécharge tes saisies pour reprendre plus tard sur le même modèle. Le fichier contient tes coordonnées si tu les as saisies : garde-le en lieu sûr. Rien n’est envoyé."));
  const draftActions=e("div",undefined,"la-actions");
  const save=e("button","Télécharger le brouillon (.json)","la-secondary");save.type="button";
  const apply=e("button","Reprendre ce brouillon","la-primary");apply.type="button";apply.hidden=true;
  const pick=e("label",undefined,"la-field la-file");pick.append(e("span","Ouvrir un brouillon Atelier"));
  const file=e("input");file.type="file";file.accept=".json,application/json";file.setAttribute("aria-describedby",uid+"-draft-status");pick.append(file);
  const draftMsg=e("p",undefined,"la-status");draftMsg.id=uid+"-draft-status";draftMsg.setAttribute("role","status");draftMsg.setAttribute("aria-live","polite");
  draftActions.append(save,apply);drafting.append(pick,draftActions,draftMsg);form.append(drafting);
  bindDraft=(read,write)=>{
   let ready=null, openSeq=0;
   save.addEventListener("click",()=>{
    try{
     const content=encodeDraft(model,read(),cards.length);
     const url=URL.createObjectURL(new Blob([content],{type:"application/json;charset=utf-8"}));
     const a=e("a");a.href=url;a.download=model.family+"-"+model.id+".brouillon.json";a.hidden=true;doc.body.append(a);
     try{a.click();}finally{a.remove();setTimeout(()=>URL.revokeObjectURL(url),5000);}
     draftMsg.textContent="Brouillon téléchargé. Le HTML final est un fichier séparé.";
    }catch(err){draftMsg.textContent=err.message;}
   });
   file.addEventListener("change",async()=>{
    const seq=++openSeq;
    ready=null;apply.hidden=true;
    const candidate=file.files?.[0];
    file.value="";
    if(!candidate){draftMsg.textContent="Aucun fichier sélectionné.";return;}
    if(candidate.size>DRAFT_BYTES){draftMsg.textContent="Brouillon trop volumineux : limite de 32 Kio.";return;}
    draftMsg.textContent="Vérification du brouillon…";
    try{
     const data=decodeDraft(await candidate.text(),model,cards.length);
     if(seq!==openSeq)return;
     ready=data;
     apply.hidden=false;
     draftMsg.textContent="Brouillon compatible. Reprendre remplacera les champs actuels de ce formulaire.";
    }catch(err){if(seq===openSeq)draftMsg.textContent=err.message||"Impossible de lire ce brouillon.";}
   });
   apply.addEventListener("click",()=>{
    if(!ready)return;
    write(ready);ready=null;apply.hidden=true;
    draftMsg.textContent="Brouillon repris. Les champs sont remplis dans cet onglet seulement.";
   });
  };
 }
 wrap.append(form);
 const frame=e("iframe",undefined,"la-preview");frame.title="Aperçu de ton site personnalisé";frame.setAttribute("sandbox","");frame.hidden=true;wrap.append(frame);panel.append(wrap);
 const values=()=>({brand:refs.brand.value,headline:refs.headline.value,intro:refs.intro.value,city:refs.city.value,email:refs.email.value,phone:refs.phone.value,cta:refs.cta.value,accent:refs.accent.value,legal:refs.legal.value,index:ix.checked,cards:cards.map((_,i)=>({title:refs["card-title"+i].value,desc:refs["card-desc"+i].value,url:refs["card-url"+i].value}))});
 bindDraft(values,v=>{
  for(const key of Object.keys(DRAFT_FIELDS))refs[key].value=v[key];
  ix.checked=v.index;
  v.cards.forEach((card,i)=>{refs["card-title"+i].value=card.title;refs["card-desc"+i].value=card.desc;refs["card-url"+i].value=card.url;});
  frame.hidden=true;frame.removeAttribute("srcdoc");status.textContent="";
 });
 function publish(which){
  status.textContent="";
  try{
   const raw=values();const html=exportPage(snapshot,raw,family,yossiCSS,model?.id);
   if(which==="preview"){frame.srcdoc=html;frame.hidden=false;frame.scrollIntoView({block:"start"});status.textContent="Aperçu affiché. Tu peux modifier les champs et le mettre à jour.";}
   else{
    const blob=new Blob([html],{type:"text/html;charset=utf-8"});const url=URL.createObjectURL(blob);const a=e("a");
    const filename=str(raw.brand,70).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"")||"mon-site";
    a.href=url;a.download=filename+".html";a.click();setTimeout(()=>URL.revokeObjectURL(url),1200);
    status.textContent="Fichier HTML autonome téléchargé. Ouvre-le dans ton navigateur pour le vérifier avant publication.";
   }
  }catch(err){status.textContent=err.message;status.scrollIntoView({block:"nearest"});}
 }
 doc.body.append(toggle,panel);
 const open=()=>{if(!panel.open){if(typeof panel.showModal==="function")panel.showModal();else panel.setAttribute("open","");}refs.brand.focus();};
 toggle.addEventListener("click",open);
 close.addEventListener("click",()=>{if(typeof panel.close==="function")panel.close();else{panel.removeAttribute("open");toggle.focus();}});panel.addEventListener("close",()=>toggle.focus());
 preview.addEventListener("click",()=>publish("preview"));
 form.addEventListener("submit",ev=>{ev.preventDefault();publish("download");});
 // Original FLUX preview has structure only and must not send customer data.
 const dummy=doc.querySelector("form[data-a-remplir]");
 if(dummy){dummy.addEventListener("submit",ev=>ev.preventDefault());const go=dummy.querySelector("[type='submit']");if(go)go.disabled=true;
  const note=e("p","Formulaire de démonstration inactif. Personnalise ce modèle pour ajouter ton propre contact.","la-demo-note");note.dataset.atelierOnly="";dummy.before(note);}
 try{if(new URLSearchParams(global.location.search).get("atelier")==="1")open();}catch{}
}
const YOSSI_STYLE=":root{color-scheme:dark;--bg:#090e18;--panel:#131c2c;--text:#f2f5fc;--muted:#b7c2d8;--accent:#92ffe6;--line:#354258;font-family:system-ui,-apple-system,sans-serif}\n*,*:before,*:after{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:radial-gradient(ellipse at 86% 0%,#182c43 0,transparent 52%),var(--bg);color:var(--text);line-height:1.55}.violet{--accent:#dbb9ff}.amber{--accent:#ffd592}.pink{--accent:#ffb5d3}a{color:inherit;text-underline-offset:.25em}a:focus-visible{outline:2px solid var(--accent);outline-offset:5px}.skip{position:absolute;left:1rem;top:1rem;transform:translateY(-200px);padding:.8rem;background:var(--text);color:var(--bg);z-index:5}.skip:focus{transform:none}\n.bar,.footer,main{max-width:1160px;margin:auto;padding-inline:clamp(1.1rem,5vw,4rem)}.bar{min-height:75px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:1rem}.brand{font-weight:900;letter-spacing:.14em;text-decoration:none}.brand span,.over,.tag{color:var(--accent);font-family:ui-monospace,monospace;font-size:.82rem}.hero{padding-block:clamp(3.2rem,8vw,7.2rem);display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:2.1rem;align-items:center}.hero.intro{grid-template-columns:1fr;padding-bottom:2.4rem}.over{letter-spacing:.13em;text-transform:uppercase}.hero h1{font-size:clamp(3rem,9vw,7rem);font-weight:900;letter-spacing:-.08em;line-height:.91;margin:.32em 0;overflow-wrap:anywhere;max-width:16ch}.lead{font-size:clamp(1.08rem,2.4vw,1.42rem);max-width:49ch;color:var(--muted)}.btn{display:inline-flex;justify-content:center;align-items:center;min-height:44px;background:var(--accent);color:#101321;padding:.65rem 1rem;border-radius:.65rem;font-weight:800;text-decoration:none}\n.signal{width:100%;max-width:100%;min-width:0;min-height:220px;aspect-ratio:4/3;display:grid;align-content:space-between;overflow:hidden;padding:1.1rem;border-radius:1.4rem;border:1px solid var(--line);background:repeating-linear-gradient(0deg,#172231 0px,#172231 2px,#111c2c 2px,#111c2c 7px)}.signal strong{font-family:ui-monospace,monospace;font-size:clamp(4rem,12vw,9rem);line-height:.85;color:var(--accent);letter-spacing:-.12em}.signal span{font-family:ui-monospace,monospace;color:var(--muted);font-size:.82rem;letter-spacing:.1em}\nsection{padding-bottom:4rem;scroll-margin-top:1rem}section h2{font-size:clamp(1.7rem,4vw,2.6rem);letter-spacing:-.04em}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}.card{display:block;border:1px solid var(--line);background:var(--panel);border-radius:1rem;padding:clamp(1rem,3vw,2rem);overflow-wrap:anywhere}.card h3{margin:.35rem 0;font-size:1.34rem;line-height:1.25}.card p,.note,.footer{color:var(--muted)}a.card{text-decoration:none}a.card:hover{border-color:var(--accent)}.footer{border-top:1px solid var(--line);padding-block:1.5rem 2.4rem}.footer p{margin:0 0 .4rem}.violet .samples{max-width:620px}.violet .samples .grid,.pink .samples .grid{grid-template-columns:1fr}.pink .samples .card{border-left:4px solid var(--accent)}.amber .samples .card:first-child{grid-column:1/-1}.teal .samples .card{min-height:150px}.note{font-size:.94rem}\n@media(max-width:680px){.hero,.grid{grid-template-columns:1fr}.hero{padding-block:3rem}.amber .samples .card:first-child{grid-column:auto}.signal{min-height:150px;aspect-ratio:2/1}.bar{min-height:60px;font-size:.88rem}}\n@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}";
const api={linkURL,contactValues,normalized,exportPage,modelFromPath,encodeDraft,decodeDraft,contactBriefs};
if(typeof module!=="undefined"&&module.exports){module.exports=api;return;}
if(global.document)if(global.document.readyState==="loading")global.document.addEventListener("DOMContentLoaded",()=>init(global.document),{once:true});else init(global.document);
})(typeof window==="undefined"?globalThis:window);
