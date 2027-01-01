/* CariCkat — navigation latérale accessible, sans dépendance. */
(function initSidebar(doc,win){
  "use strict";
  const root=doc.getElementById("cc-side-index");
  if(!root||root.dataset.ready==="1")return;
  const panel=root.querySelector(".cc-side-panel"),tab=root.querySelector(".cc-side-tab"),edge=root.querySelector(".cc-side-edge"),closeButton=root.querySelector(".cc-side-close"),scrim=root.querySelector(".cc-side-scrim");
  if(!panel||!tab||!edge||!closeButton||!scrim)return;
  const hover=win.matchMedia("(any-hover: hover) and (any-pointer: fine)");
  let opened=false,mode="",suppressHover=false;
  function open(kind){
    if(opened)return;
    opened=true;mode=kind;
    root.classList.add("is-open");panel.inert=false;panel.setAttribute("aria-hidden","false");
    tab.setAttribute("aria-expanded","true");tab.setAttribute("aria-label","Fermer le sommaire CariCkat");
  }
  function close(restore=false,explicit=false){
    if(!opened)return;
    if(explicit)suppressHover=true;
    if(restore||panel.contains(doc.activeElement))tab.focus({preventScroll:true});
    opened=false;mode="";
    panel.inert=true;panel.setAttribute("aria-hidden","true");root.classList.remove("is-open");
    tab.setAttribute("aria-expanded","false");tab.setAttribute("aria-label","Ouvrir le sommaire CariCkat");
  }
  function onHover(e){if(hover.matches&&e.pointerType==="mouse"&&!suppressHover)open("hover")}
  edge.addEventListener("pointerenter",onHover);
  tab.addEventListener("pointerenter",onHover);
  root.addEventListener("pointerleave",e=>{
    if(e.pointerType!=="mouse")return;
    suppressHover=false;
    if(hover.matches&&opened&&mode!=="keyboard")close();
  });
  tab.addEventListener("click",e=>{
    if(opened){close(true,true);return}
    const keyboard=e.detail===0;
    open(keyboard?"keyboard":"click");
    if(keyboard)closeButton.focus({preventScroll:true});
  });
  closeButton.addEventListener("click",()=>close(true,true));
  scrim.addEventListener("click",()=>close(false,true));
  doc.addEventListener("pointerdown",e=>{
    if(!root.contains(e.target)){suppressHover=false;if(opened)close()}
  },true);
  doc.addEventListener("focusin",e=>{if(opened&&!root.contains(e.target))close()});
  doc.addEventListener("keydown",e=>{
    if(e.key==="Escape"&&opened){e.preventDefault();close(true,true)}
  });
  if(hover.addEventListener)hover.addEventListener("change",()=>{suppressHover=false;close()});
  win.addEventListener("pageshow",()=>{suppressHover=false;close()});
  root.dataset.ready="1";root.hidden=false;
})(document,window);

/* CariCkat — dissuasion de copie des images publiques, sans bloquer le zoom. */
(function protectPublicImages(doc){
  "use strict";
  if(doc.documentElement.dataset.ccImageProtection==="1")return;
  doc.documentElement.dataset.ccImageProtection="1";
  const selector='img, picture, canvas, svg image';
  const isImage=target=>target instanceof Element && !!target.closest(selector) && !target.closest('[data-allow-download],a[download]');
  const style=doc.createElement('style');
  style.textContent='img:not([data-allow-download]),picture,canvas{-webkit-touch-callout:none;-webkit-user-drag:none;user-select:none;-webkit-user-select:none}';
  doc.head.appendChild(style);
  for(const type of ['contextmenu','dragstart','copy']){
    doc.addEventListener(type,event=>{if(isImage(event.target))event.preventDefault()},true);
  }
  function mark(root){
    if(root instanceof Element && root.matches('img') && isImage(root))root.draggable=false;
    if(root.querySelectorAll)root.querySelectorAll('img').forEach(img=>{if(isImage(img))img.draggable=false});
  }
  mark(doc);
  new MutationObserver(records=>{for(const record of records)for(const node of record.addedNodes)mark(node)}).observe(doc.documentElement,{childList:true,subtree:true});
})(document);


/* CariCkat — rouleau d'exposition. Les cartes originales restent dans le DOM.
   Uniquement les cinq vitrines artistiques et la galerie, sans dépendance. */
(function initArtworkReel(doc,win){
"use strict";
const allowed=new Set(["caricatures","animaux","expression-corporelle","heros","originaux","galerie"]);
if(!doc.body.classList.contains("cc-studio")||!allowed.has(doc.body.dataset.ccPage))return;
const grids=[...doc.querySelectorAll("main .section-gallery-preview .gallery-grid")].filter(g=>g.querySelectorAll(":scope > .art-card").length>1);
if(!grids.length)return;
const style=doc.createElement("style");
style.id="cc-artwork-reel-style";
style.textContent="\nbody.cc-studio .gallery-grid.cc-art-reel{display:grid!important;grid-template-columns:clamp(108px,15vw,190px) minmax(0,1fr)!important;gap:clamp(12px,2vw,24px)!important;align-items:start;overflow:visible!important;margin-top:0;min-width:0}\nbody.cc-studio .cc-art-reel>[hidden]{display:none!important}\nbody.cc-studio .cc-art-reel .cc-reel-rail{position:sticky;top:var(--cc-reel-top,120px);min-width:0;display:grid;gap:7px;align-self:start;max-height:calc(100dvh - var(--cc-reel-top,120px) - 16px);padding:10px;border:1px solid #fff;border-radius:17px;background:linear-gradient(145deg,#ffffffe8,#edf3f7bd);box-shadow:0 6px 24px #17243a19;box-sizing:border-box}\nbody.cc-studio .cc-reel-rail-head{display:flex;flex-direction:column;gap:3px;color:#21374e;font-size:.81rem;line-height:1.3}\nbody.cc-studio .cc-reel-rail-head strong{font-size:.94rem}\nbody.cc-studio .cc-reel-thumbs{display:flex;flex-direction:column;gap:9px;min-height:0;max-height:calc(100dvh - var(--cc-reel-top,120px) - 130px);overflow-y:auto;overflow-x:hidden;scrollbar-width:thin;overscroll-behavior-y:contain;padding:3px;scrollbar-color:#93a9c1 transparent}\nbody.cc-studio .cc-reel-thumb{position:relative;display:grid;grid-template-columns:minmax(0,1fr);justify-items:center;gap:4px;width:100%;flex-shrink:0;padding:5px;border:1px solid #cbd6e2;border-radius:10px;color:#24374a;background:#ffffffa8;cursor:pointer;font:600 .72rem/1.2 system-ui,sans-serif;text-align:center}\nbody.cc-studio .cc-reel-thumb[aria-pressed=\"true\"]{border:2px solid #173b79;padding:4px;box-shadow:0 0 0 2px #173b7920;background:#fff}\nbody.cc-studio .cc-reel-thumb-frame{position:relative;display:grid;place-items:center;width:100%;height:clamp(64px,12vh,110px);overflow:hidden;background:#e6e9ed;border-radius:5px}\nbody.cc-studio .cc-reel-thumb-frame img{display:block;width:100%;height:100%;object-fit:contain;filter:none;transform:none;border:0;border-radius:0;box-shadow:none;padding:0}\nbody.cc-studio .cc-reel-thumb-frame .cc-reel-specimen{position:absolute;inset:auto 0;top:45%;font-size:.56rem;letter-spacing:.1em;color:white;text-shadow:0 1px 3px #000;transform:rotate(-24deg);pointer-events:none}\nbody.cc-studio .cc-reel-thumb-label{overflow-wrap:anywhere}\nbody.cc-studio .cc-reel-stage{min-width:0;display:grid;gap:10px;align-self:start;position:sticky;top:var(--cc-reel-top,120px)}\nbody.cc-studio .cc-reel-toolbar{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:7px;color:#233c55}\nbody.cc-studio .cc-reel-controls{display:flex;align-items:center;gap:6px;flex-wrap:wrap}\nbody.cc-studio .cc-reel-control,body.cc-studio .cc-reel-grid-toggle{font:600 .8rem/1.25 system-ui,sans-serif;min-height:40px;padding:7px 12px;border:1px solid #c2d0df;border-radius:9px;background:#ffffffd9;color:#173b79;cursor:pointer;box-shadow:0 2px 6px #17243a12}\nbody.cc-studio .cc-reel-control:disabled{opacity:.42;cursor:default}\nbody.cc-studio .cc-reel-thumb:focus-visible,body.cc-studio .cc-reel-control:focus-visible,body.cc-studio .cc-reel-grid-toggle:focus-visible{outline:2px solid #173b79;outline-offset:3px}\nbody.cc-studio .cc-reel-count{font:600 .82rem/1.4 system-ui,sans-serif;min-width:48px;text-align:center;font-variant-numeric:tabular-nums}\nbody.cc-studio .cc-reel-stage>.art-card.cc-reel-card{display:grid!important;grid-template-columns:minmax(0,1.8fr) minmax(145px,.8fr);gap:clamp(12px,2.4vw,28px);align-items:center;min-width:0;width:100%;margin:0;padding:clamp(12px,2vw,22px);box-sizing:border-box;border:1px solid #fff;border-radius:20px;background:linear-gradient(145deg,#ffffffe9,#f2f6fbc7);box-shadow:0 12px 30px #17243a20;opacity:1!important;transform:none!important;overflow:visible}\nbody.cc-studio .cc-reel-stage>.art-card.cc-reel-card[hidden]{display:none!important}\nbody.cc-studio .cc-reel-media{display:grid;place-items:center;min-width:0;min-height:0;width:100%;background:#eef1f4;border-radius:12px;padding:8px;box-sizing:border-box}\nbody.cc-studio .cc-reel-media>img,body.cc-studio .cc-reel-media .source-trigger img,body.cc-studio .cc-reel-media>a>img{display:block;width:100%;height:clamp(210px,calc(100dvh - var(--cc-reel-top,120px) - 120px),700px);max-width:100%;max-height:none;object-fit:contain;aspect-ratio:auto;filter:none;transform:none;border:0;border-radius:6px;box-shadow:none;padding:0;background:transparent}\nbody.cc-studio .cc-reel-media>.source-trigger,body.cc-studio .cc-reel-media>a{width:100%;min-width:0}\nbody.cc-studio .cc-reel-details{min-width:0;display:grid;gap:10px;align-content:center;overflow-wrap:anywhere}\nbody.cc-studio .cc-reel-details h3{margin:0;padding:0;font-size:clamp(1.15rem,2.3vw,2rem);line-height:1.15}\nbody.cc-studio .cc-reel-details .art-meta{font-size:clamp(.8rem,1.15vw,1rem);margin:0;padding:0;line-height:1.55}\nbody.cc-studio .cc-reel-details .source-bubbles{position:static;display:grid;gap:8px;pointer-events:auto}\nbody.cc-studio .cc-reel-details .source-bubble,body.cc-studio .cc-reel-details .source-bubble:hover,body.cc-studio .source-master-card.active .cc-reel-details .source-bubble{position:static;width:100%;height:auto;min-height:54px;padding:8px;box-sizing:border-box;border-radius:10px;opacity:1;transform:none;pointer-events:auto}\nbody.cc-studio .cc-reel-details .source-bubble.is-coming{opacity:.75}\nbody.cc-studio .cc-reel-stage .cc-reel-help{font-size:.76rem;color:#425870;margin:0;text-align:center}\nbody.cc-studio .cc-art-reel.cc-reel-overview{display:block!important}\nbody.cc-studio .cc-reel-overview .cc-reel-rail{display:none}\nbody.cc-studio .cc-reel-overview .cc-reel-stage{position:static;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:16px}\nbody.cc-studio .cc-reel-overview .cc-reel-toolbar,body.cc-studio .cc-reel-overview .cc-reel-help{grid-column:1/-1}\nbody.cc-studio .cc-reel-overview .cc-reel-controls{display:none}\nbody.cc-studio .cc-reel-overview .cc-reel-stage>.art-card.cc-reel-card{display:flex!important;flex-direction:column;align-items:stretch;gap:9px}\nbody.cc-studio .cc-reel-overview .cc-reel-media>img,body.cc-studio .cc-reel-overview .cc-reel-media .source-trigger img,body.cc-studio .cc-reel-overview .cc-reel-media>a>img{height:clamp(160px,24vw,240px)}\nbody.cc-studio .cc-reel-overview .cc-reel-details h3{font-size:1.1rem}\n@media(max-width:850px){\nbody.cc-studio .gallery-grid.cc-art-reel{grid-template-columns:minmax(0,1fr)!important;gap:12px!important}\nbody.cc-studio .cc-art-reel .cc-reel-rail,body.cc-studio .cc-reel-stage{position:static;max-height:none}\nbody.cc-studio .cc-reel-rail-head{flex-direction:row;align-items:center;justify-content:space-between}\nbody.cc-studio .cc-reel-thumbs{flex-direction:row;overflow-x:auto;overflow-y:hidden;max-height:none;overscroll-behavior-y:auto;overscroll-behavior-x:contain}\nbody.cc-studio .cc-reel-thumb{width:88px}\nbody.cc-studio .cc-reel-thumb-frame{height:72px}\nbody.cc-studio .cc-reel-stage>.art-card.cc-reel-card{grid-template-columns:minmax(0,1fr);padding:10px;gap:12px}\nbody.cc-studio .cc-reel-media>img,body.cc-studio .cc-reel-media .source-trigger img,body.cc-studio .cc-reel-media>a>img{height:clamp(210px,54svh,480px)}\nbody.cc-studio .cc-reel-details{padding:4px 6px}\n}\n";
doc.head.append(style);
const make=(tag,cls,label)=>{const e=doc.createElement(tag);if(cls)e.className=cls;if(label)e.textContent=label;return e};
function stickyOffset(){
 const header=doc.querySelector(".site-header,.header"),tabs=doc.querySelector(".boutique-fixed-orbit");
 const bottom=e=>{if(!e)return 0;const r=e.getBoundingClientRect();return r.top>=-4&&r.top<200?Math.max(0,r.bottom):0};
 const h=header?header.getBoundingClientRect().height+18:90;
 doc.documentElement.style.setProperty("--cc-reel-top",Math.ceil(Math.max(h,bottom(header),bottom(tabs))+10)+"px");
}
stickyOffset();
win.addEventListener("resize",stickyOffset,{passive:true});
for(const grid of grids){
 if(grid.dataset.ccReel==="1")continue;
 const cards=[...grid.querySelectorAll(":scope > .art-card")];
 const items=cards.map(card=>({card,img:card.querySelector("img"),title:card.querySelector("h3")?.textContent.trim()}));
 if(items.some(i=>!i.img||!i.title))continue;
 const rail=make("aside","cc-reel-rail"),head=make("div","cc-reel-rail-head");
 head.append(make("strong","","Rouleau des œuvres"),make("span","",items.length+" œuvres"));
 const thumbs=make("div","cc-reel-thumbs");thumbs.setAttribute("role","group");thumbs.setAttribute("aria-label","Choisir une œuvre");
 rail.append(head,thumbs);
 const stage=make("div","cc-reel-stage"),toolbar=make("div","cc-reel-toolbar"),controls=make("div","cc-reel-controls");
 const prev=make("button","cc-reel-control","← Précédente"),next=make("button","cc-reel-control","Suivante →"),count=make("span","cc-reel-count");
 prev.type=next.type="button";count.setAttribute("aria-live","polite");controls.append(prev,count,next);
 const toggle=make("button","cc-reel-grid-toggle","Vue d’ensemble");toggle.type="button";toggle.setAttribute("aria-pressed","false");
 toolbar.append(controls,toggle);stage.append(toolbar);
 const help=make("p","cc-reel-help","Survolez ou sélectionnez un dessin dans le rouleau. Sur téléphone, faites défiler les miniatures.");
 let index=0,overview=false,hoverTimer=0;
 const buttons=[];
 function select(i,scrollThumb){
  if(i<0||i>=items.length)return;
  index=i;
  items.forEach((item,n)=>{
   item.card.hidden=!overview&&n!==i;
   if(n!==i)item.card.classList.remove("active");
   buttons[n].setAttribute("aria-pressed",String(n===i));
  });
  items[i].img.loading="eager";
  count.textContent=(i+1)+" / "+items.length;
  prev.disabled=i===0;next.disabled=i===items.length-1;
  if(scrollThumb){
   const b=buttons[i],r=thumbs.getBoundingClientRect(),t=b.getBoundingClientRect();
   if(t.top<r.top)thumbs.scrollTop-=r.top-t.top;
   else if(t.bottom>r.bottom)thumbs.scrollTop+=t.bottom-r.bottom;
   if(t.left<r.left)thumbs.scrollLeft-=r.left-t.left;
   else if(t.right>r.right)thumbs.scrollLeft+=t.right-r.right;
  }
 }
 items.forEach((item,i)=>{
  const {card,img,title}=item;
  const thumb=make("button","cc-reel-thumb");thumb.type="button";thumb.setAttribute("aria-label","Afficher "+title);thumb.setAttribute("aria-pressed","false");
  const frame=make("span","cc-reel-thumb-frame"),mini=make("img");
  mini.alt="";mini.loading="lazy";mini.decoding="async";mini.draggable=false;mini.src=img.getAttribute("src");
  frame.append(mini);
  if(card.querySelector('[aria-label="Spécimen"]'))frame.append(make("span","cc-reel-specimen","SPÉCIMEN"));
  mini.addEventListener("error",()=>{mini.hidden=true;frame.append(make("span","","Visuel indisponible"))},{once:true});
  thumb.append(frame,make("span","cc-reel-thumb-label",title));thumbs.append(thumb);buttons.push(thumb);
  thumb.addEventListener("click",()=>select(i,false));
  thumb.addEventListener("pointerenter",e=>{if(e.pointerType==="mouse"&&!overview){win.clearTimeout(hoverTimer);hoverTimer=win.setTimeout(()=>select(i,false),110)}});
  thumb.addEventListener("pointerleave",()=>win.clearTimeout(hoverTimer));
  thumb.addEventListener("keydown",e=>{
   const step={ArrowDown:1,ArrowRight:1,ArrowUp:-1,ArrowLeft:-1}[e.key];
   const target=e.key==="Home"?0:e.key==="End"?items.length-1:step?Math.max(0,Math.min(items.length-1,i+step)):null;
   if(target===null)return;e.preventDefault();select(target,true);buttons[target].focus({preventScroll:true});
  });
  const media=make("div","cc-reel-media"),details=make("div","cc-reel-details");
  const imageHost=img.parentElement!==card&&img.parentElement.matches("button,a,picture")?img.parentElement:img;
  media.append(imageHost);
  for(const child of [...card.childNodes]){
   if(child.nodeType===1&&child.classList.contains("cc-original-unavailable"))media.append(child);
   else details.append(child);
  }
  card.append(media,details);card.classList.add("cc-reel-card");stage.append(card);
 });
 stage.append(help);grid.append(rail,stage);grid.classList.add("cc-art-reel");grid.dataset.ccReel="1";
 prev.addEventListener("click",()=>select(index-1,true));next.addEventListener("click",()=>select(index+1,true));
 toggle.addEventListener("click",()=>{
  overview=!overview;grid.classList.toggle("cc-reel-overview",overview);
  toggle.setAttribute("aria-pressed",String(overview));toggle.textContent=overview?"Revenir au rouleau":"Vue d’ensemble";
  select(index,true);
 });
 select(0,false);
}
})(document,window);
