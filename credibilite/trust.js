/* LEVIF — opt-in, contextual and local. No external SDK, tracking, cookies or API calls. */
(()=>{
"use strict";
const cfg=window.LEVIF_TRUST_CONFIG;
if(cfg?.version!==1||cfg.publicationEnabled!==true)return;
const brands={carickat:"CariCkat",flux:"FLUX",yossy:"YOSSY",beb:"BÉB"};
const text=(v,max=500)=>typeof v==="string"&&v.trim().length>0&&v.trim().length<=max?v.trim():null;
const date=v=>typeof v==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&Number.isFinite(Date.parse(v))&&new Date(v).toISOString().slice(0,10)===v&&v<=new Date().toISOString().slice(0,10);
const url=v=>{try{const u=new URL(v);return u.protocol==="https:"&&!u.username&&!u.password&&!u.port?u.href:null}catch{return null}};
const google=(v,kind)=>{const s=url(v);if(!s)return null;const u=new URL(s);
 if(u.hostname==="g.page"&&u.pathname.length>1&&(kind==="profile"||u.pathname.endsWith("/review")))return s;
 if(kind==="profile"&&u.hostname==="maps.app.goo.gl"&&u.pathname.length>1)return s;
 if(kind==="profile"&&["google.com","www.google.com","maps.google.com"].includes(u.hostname)&&(u.pathname.startsWith("/maps/")||(u.pathname==="/maps"&&/^\d+$/.test(u.searchParams.get("cid")||""))))return s;
 if(kind==="review"&&["search.google.com","www.google.com"].includes(u.hostname)&&u.pathname==="/local/writereview"&&u.searchParams.get("placeid"))return s;
 return null;
};
const node=(tag,value,cls)=>{const e=document.createElement(tag);if(value)e.textContent=value;if(cls)e.className=cls;return e};
const link=(label,href)=>{const a=node("a",label);a.href=href;a.target="_blank";a.rel="noopener noreferrer";return a};
const list=v=>Array.isArray(v)?v:[];
const valid=(r,brand)=>r?.approved===true&&r.brand===brand&&date(r.verifiedOn)&&!!text(r.title,120)&&!!url(r.sourceUrl);
const active=(r)=>!r.expiresOn||(typeof r.expiresOn==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(r.expiresOn)&&r.expiresOn>=new Date().toISOString().slice(0,10));
const dateLabel=v=>new Intl.DateTimeFormat("fr-FR",{dateStyle:"medium",timeZone:"UTC"}).format(new Date(v+"T00:00:00Z"));
function section(title){const el=node("div",null,"lt-group");el.append(node("h3",title));return el}
function grid(group){const el=node("div",null,"lt-grid");group.append(el);return el}
function card(title,description,source,label,verified){const el=node("article",null,"lt-card");el.append(node("h4",title));if(description)el.append(node("p",description));if(source)el.append(link(label,source));if(verified)el.append(node("small","Vérifié le "+dateLabel(verified)));return el}
for(const slot of document.querySelectorAll("[data-levif-trust]")){
 const brand=slot.dataset.levifTrust,context=slot.dataset.levifContext;
 if(!Object.hasOwn(brands,brand)||!["home","gallery","shop","contact","support","offers","about","project"].includes(context))continue;
 const data=cfg.universes?.[brand];if(data?.enabled!==true)continue;
 const content=document.createDocumentFragment(),g=data.google;
 // CariCkat: one discreet external review link, no duplicated Google review panel.
 // Keep any independently approved references in their existing trust section.
 if(brand==="carickat"&&g?.approved===true&&g.brand===brand&&date(g.verifiedOn)){
  const review=google(g.reviewUrl,"review");
  if(review){
   const wrap=node("div",null,"cc-google-review-link");
   wrap.style.cssText="display:flex;justify-content:center;align-items:center;margin:16px auto 22px;padding:0 12px;box-sizing:border-box;max-width:1120px";
   const a=link("Laisser un avis sur Google",review);
   a.setAttribute("aria-label","Laisser un avis sur Google pour LEVIF Art (nouvel onglet)");
   a.title="Fiche Google officielle LEVIF Art";
   a.style.cssText="display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:9px 18px;border:1px solid #c7d2df;border-radius:999px;background:rgba(255,255,255,.82);color:#173b79;font:600 .85rem/1.35 system-ui,sans-serif;text-decoration:none;box-shadow:0 3px 12px #17243a14;text-align:center";
   wrap.append(a);slot.after(wrap);
  }
 }
 if(brand!=="carickat"&&g?.approved===true&&g.brand===brand&&date(g.verifiedOn)){
  const profile=google(g.profileUrl,"profile"),review=google(g.reviewUrl,"review");
  if(profile||review){
   const el=section("Avis Google"),rating=g.rating,count=g.reviewCount;
   if(text(g.profileName,120))el.append(node("p","Fiche Google : "+g.profileName));
   // Aggregate only, never inferred from selected testimonials. A dated snapshot, not live.
   if(profile&&typeof rating==="number"&&Number.isFinite(rating)&&rating>=1&&rating<=5&&Number.isSafeInteger(count)&&count>0&&date(g.ratingAsOf)){
    const row=node("p",null,"lt-rating");const stars=node("span","★","lt-stars");stars.setAttribute("aria-hidden","true");row.append(stars,node("strong",new Intl.NumberFormat("fr-FR",{maximumFractionDigits:1}).format(rating)+" / 5"),node("span","· "+count+" avis Google"));el.append(row,node("small","Note globale relevée le "+dateLabel(g.ratingAsOf)+" — non actualisée en direct."));
   }
   const actions=node("div",null,"lt-actions");if(profile)actions.append(link("Consulter les avis Google",profile));if(review)actions.append(link("Donner votre avis sur Google",review));el.append(actions);content.append(el);
  }
 }
 const testimonials=list(data.testimonials).filter(r=>valid(r,brand)&&active(r)&&r.publicationConsent===true&&text(r.quote,1200)&&text(r.author,100));
 if(testimonials.length){
  const el=section("Témoignages clients sélectionnés"),items=grid(el);
  for(const r of testimonials){const a=node("article",null,"lt-card");a.append(node("blockquote",r.quote),node("p",r.author),link("Source publique",url(r.sourceUrl)),node("small","Vérifié le "+dateLabel(r.verifiedOn)));items.append(a)}
  content.append(el);
 }
 for(const [key,title] of [["partners","Partenaires confirmés"],["certifications","Certifications obtenues"],["references","Références et réalisations"],["press","Presse et publications"]]){
  const records=list(data[key]).filter(r=>valid(r,brand)&&active(r)&&(key!=="references"||r.publicationConsent===true)&&(key!=="partners"||r.publicationConsent===true));
  if(!records.length)continue;const el=section(title),items=grid(el);
  for(const r of records)items.append(card(r.title,text(r.description),url(r.sourceUrl),"Voir la source",r.verifiedOn));content.append(el);
 }
 // Contextual sponsor placements only; no profiling, impression tracking or ad network.
 if(cfg.advertisingEnabled===true&&data.advertising?.enabled===true){
  const ads=list(data.advertising.placements).filter(r=>valid(r,brand)&&active(r)&&r.publicationConsent===true&&list(r.contexts).includes(context)&&["sponsor","affiliate","advertisement"].includes(r.kind)&&text(r.advertiser,100)&&url(r.destinationUrl));
  if(ads.length){const el=section("Publicité et partenariats rémunérés"),items=grid(el);
   for(const r of ads.slice(0,2)){const a=card(r.title,text(r.description),null,null,r.verifiedOn);a.prepend(node("small",({sponsor:"Sponsorisé",affiliate:"Lien affilié",advertisement:"Publicité"})[r.kind]+" · "+r.advertiser,"lt-disclosure"));const cta=link("Découvrir l’offre",url(r.destinationUrl));cta.rel="sponsored noopener noreferrer";a.append(cta);items.append(a)}content.append(el);
  }
 }
 if(!content.childNodes.length)continue;
 slot.append(node("h2","Confiance et références — "+brands[brand]),content);
 slot.hidden=false;
 const container=slot.closest('[data-levif-trust-container]');if(container){container.hidden=false;document.querySelector('[data-levif-trust-nav]')?.removeAttribute('hidden');}
}
})();
