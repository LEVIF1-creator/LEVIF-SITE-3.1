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



/* CariCkat — rouleau d'exposition : survol = image seule, sortie = page originale. */
function initVitrineArtworkReel(doc,win){
"use strict";
const allowed=new Set(["caricatures","animaux","expression-corporelle","heros","originaux"]);
if(!doc.body.classList.contains("cc-studio")||!allowed.has(doc.body.dataset.ccPage))return;
const main=doc.querySelector("main");
const grid=main?.querySelector(".section-gallery-preview .gallery-grid");
if(!grid||grid.dataset.ccReel==="1")return;
const cards=[...grid.querySelectorAll(":scope > .art-card")];
const items=cards.map(card=>({card,img:card.querySelector("img"),title:card.querySelector("h3")?.textContent.trim(),specimen:!!card.querySelector('[aria-label="Spécimen"]')}));
if(items.length<2||items.some(i=>!i.img||!i.title||!i.img.getAttribute("src")))return;
const style=doc.createElement("style");style.id="cc-artwork-reel-style";style.textContent="\nbody.cc-studio main.cc-hover-gallery{--cc-roll-width:clamp(108px,13vw,184px);--cc-roll-left:clamp(16px,2.7vw,40px);--cc-roll-top:140px}\nbody.cc-studio main.cc-hover-gallery .gallery-grid.cc-hover-originals{display:block!important;min-width:0;margin-top:0}\nbody.cc-studio .cc-hover-originals>.art-card[hidden]{display:none!important}\nbody.cc-studio .cc-hover-originals>.art-card.cc-hover-original{display:block!important;opacity:1!important;transform:none!important;min-width:0;width:100%;margin:0;padding:14px 18px;box-sizing:border-box;overflow:visible}\nbody.cc-studio .cc-hover-originals>.art-card.cc-hover-original[hidden]{display:none!important}\nbody.cc-studio .cc-hover-original>.cc-hover-media{display:none!important}\nbody.cc-studio .cc-hover-original>h3{margin:0 0 6px;padding:0}\nbody.cc-studio .cc-hover-original>.art-meta{margin:0;padding:0}\nbody.cc-studio .cc-hover-original>.source-bubbles{position:static;display:flex;flex-wrap:wrap;gap:8px;pointer-events:auto;margin-top:12px}\nbody.cc-studio .cc-hover-original .source-bubble,body.cc-studio .cc-hover-original .source-bubble:hover,body.cc-studio .cc-hover-original.active .source-bubble{position:static;flex:1 1 125px;width:auto;height:auto;min-height:54px;padding:8px 12px;box-sizing:border-box;border-radius:12px;opacity:1;transform:none;pointer-events:auto}\nbody.cc-studio .cc-hover-original .source-bubble.is-coming{opacity:.75}\nbody.cc-studio .cc-hover-rail{box-sizing:border-box;display:flex;flex-direction:column;gap:8px;padding:8px;border:1px solid #fff;border-radius:18px;background:linear-gradient(145deg,#ffffffe8,#edf3f7bd);box-shadow:0 6px 24px #17243a19;min-width:0;scrollbar-width:thin;scrollbar-color:#93a9c1 transparent}\nbody.cc-studio .cc-hover-thumb{box-sizing:border-box;position:relative;display:grid;place-items:center;gap:4px;flex-shrink:0;width:100%;padding:5px;border:1px solid #cbd6e2;border-radius:10px;color:#24374a;background:#ffffffa8;cursor:pointer;font:600 .72rem/1.2 system-ui,sans-serif;text-align:center}\nbody.cc-studio .cc-hover-thumb[aria-pressed=\"true\"],body.cc-studio .cc-hover-thumb:hover{border-color:#173b79;box-shadow:0 0 0 1px #173b7940;background:#fff}\nbody.cc-studio .cc-hover-thumb:focus-visible,body.cc-studio .cc-hover-close:focus-visible{outline:2px solid #173b79;outline-offset:2px}\nbody.cc-studio .cc-hover-frame{position:relative;display:grid;place-items:center;width:100%;height:clamp(74px,14vh,130px);min-width:0;background:#e6e9ed;border-radius:6px;overflow:hidden}\nbody.cc-studio .cc-hover-frame img{display:block;width:100%;height:100%;object-fit:contain;filter:none;transform:none;border:0;border-radius:0;box-shadow:none;padding:0}\nbody.cc-studio .cc-hover-specimen{position:absolute;top:48%;left:50%;transform:translate(-50%,-50%) rotate(-24deg);color:white;text-shadow:0 1px 5px #000;letter-spacing:.12em;font-weight:700;white-space:nowrap;pointer-events:none}\nbody.cc-studio .cc-hover-frame .cc-hover-specimen{font-size:.58rem}\nbody.cc-studio .cc-hover-preview{position:fixed;z-index:1300;top:var(--cc-preview-top,140px);left:var(--cc-preview-left,210px);right:var(--cc-preview-right,100px);bottom:18px;display:grid;place-items:center;padding:clamp(10px,2vw,24px);box-sizing:border-box;background:linear-gradient(145deg,#f9fafbf5,#e8eef4f5);border:1px solid #fff;border-radius:20px;box-shadow:0 12px 48px #17243a44;pointer-events:none;overflow:hidden}\nbody.cc-studio .cc-hover-preview[hidden]{display:none!important}\nbody.cc-studio .cc-hover-preview-media{position:relative;width:100%;height:100%;display:grid;place-items:center;min-height:0;min-width:0}\nbody.cc-studio .cc-hover-preview-media>img{display:block;width:100%;height:100%;min-height:0;min-width:0;object-fit:contain;filter:none;transform:none;border:0;border-radius:4px;box-shadow:none;padding:0}\nbody.cc-studio .cc-hover-preview-media>.cc-hover-specimen{font-size:clamp(18px,4vw,48px)}\nbody.cc-studio .cc-hover-close{display:none;position:absolute;z-index:1;top:10px;right:10px;width:42px;height:42px;border-radius:50%;border:1px solid #cbd6e2;background:white;color:#173b79;font:400 27px/1 system-ui;cursor:pointer}\nbody.cc-studio .cc-hover-preview.is-pinned{pointer-events:auto;z-index:3000}\nbody.cc-studio .cc-hover-preview.is-pinned .cc-hover-close{display:block}\n@media(min-width:851px){\nbody.cc-studio main.cc-hover-gallery{padding-left:calc(var(--cc-roll-left) + var(--cc-roll-width) + 18px)!important;padding-right:clamp(28px,5vw,82px)!important}\nbody.cc-studio main.cc-hover-gallery>.cc-hover-rail{position:fixed;z-index:90;top:var(--cc-roll-top);bottom:18px;left:var(--cc-roll-left);width:var(--cc-roll-width);overflow-y:auto;overflow-x:hidden;overscroll-behavior-y:contain}\nbody.cc-studio main.cc-hover-gallery>.cc-hover-rail.cc-rail-outside{visibility:hidden;pointer-events:none}\nbody.cc-studio main.cc-hover-gallery .cc-room{width:100%;max-width:var(--studio-max,1420px)}\n}\n@media(max-width:850px){\nbody.cc-studio main.cc-hover-gallery>.cc-hover-rail{position:relative;margin:12px auto;width:calc(100% - 24px);flex-direction:row;overflow-x:auto;overflow-y:hidden;overscroll-behavior-x:contain}\nbody.cc-studio .cc-hover-thumb{width:94px}\nbody.cc-studio .cc-hover-frame{height:80px}\nbody.cc-studio .cc-hover-preview{inset:12px;z-index:3000;padding:12px}\nbody.cc-studio .cc-hover-preview-media{max-height:100%}\n}\n\n/* Contraindre le visuel à la boîte, sans rognage ni déformation. */\nbody.cc-studio .cc-hover-thumb{grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto;min-width:0}\nbody.cc-studio .cc-hover-frame{display:block;position:relative;box-sizing:border-box;width:100%;height:clamp(110px,21vh,190px);min-height:0;max-height:none;overflow:hidden}\nbody.cc-studio .cc-hover-frame>img{position:absolute!important;inset:0!important;display:block!important;width:100%!important;height:100%!important;min-width:0!important;min-height:0!important;max-width:100%!important;max-height:100%!important;aspect-ratio:auto!important;object-fit:contain!important;object-position:50% 50%!important;margin:0!important;padding:0!important;transform:none!important}\nbody.cc-studio .cc-hover-preview{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr)}\nbody.cc-studio .cc-hover-preview-media{position:relative;display:block;min-width:0;min-height:0;width:100%;height:100%;overflow:hidden}\nbody.cc-studio .cc-hover-preview-media>img{position:absolute!important;inset:0!important;display:block!important;width:100%!important;height:100%!important;min-width:0!important;min-height:0!important;max-width:100%!important;max-height:100%!important;aspect-ratio:auto!important;object-fit:contain!important;object-position:50% 50%!important;margin:0!important;padding:0!important;transform:none!important}\nbody.cc-studio .cc-hover-specimen[hidden]{display:none!important}\n@media(max-width:850px){body.cc-studio .cc-hover-frame{height:110px}}\n";doc.head.append(style);
const make=(tag,cls,label)=>{const e=doc.createElement(tag);if(cls)e.className=cls;if(label)e.textContent=label;return e};
const rail=make("aside","cc-hover-rail");rail.setAttribute("aria-label","Rouleau des œuvres");
const preview=make("div","cc-hover-preview");preview.hidden=true;preview.setAttribute("aria-hidden","true");
const media=make("div","cc-hover-preview-media"),large=make("img"),mark=make("span","cc-hover-specimen","SPÉCIMEN");
large.alt="";large.draggable=false;mark.hidden=true;
const close=make("button","cc-hover-close","×");close.type="button";close.setAttribute("aria-label","Fermer l’aperçu");
media.append(large,mark);preview.append(media,close);doc.body.append(preview);
const desktop=win.matchMedia("(min-width:851px)");
const buttons=[];let selected=0,pinned=false,hoverTimer=0,opener=null;
function hide(restore=false){
 win.clearTimeout(hoverTimer);pinned=false;preview.hidden=true;preview.classList.remove("is-pinned");preview.setAttribute("aria-hidden","true");preview.removeAttribute("role");preview.removeAttribute("aria-modal");if(restore&&opener)opener.focus({preventScroll:true});opener=null;
}
function updateLayout(){
 const header=doc.querySelector(".site-header,.header"),tabs=doc.querySelector(".boutique-fixed-orbit");
 const bottom=e=>{if(!e)return 0;const r=e.getBoundingClientRect();return r.top>=-4&&r.top<200?Math.max(0,r.bottom):0};
 const top=Math.ceil(Math.max(header?header.getBoundingClientRect().height+18:80,bottom(header),bottom(tabs))+8);
 main.style.setProperty("--cc-roll-top",top+"px");
 const r=rail.getBoundingClientRect(),m=main.getBoundingClientRect();
 preview.style.setProperty("--cc-preview-top",top+"px");
 preview.style.setProperty("--cc-preview-left",Math.ceil(r.right+12)+"px");
 preview.style.setProperty("--cc-preview-right",Math.max(24,Math.round(win.innerWidth-m.right)+Math.round(win.innerWidth*.055))+"px");
 rail.classList.toggle("cc-rail-outside",desktop.matches&&(m.bottom<top+80||m.top>win.innerHeight));
}
function select(i){
 selected=i;
 items.forEach((item,n)=>{item.card.hidden=n!==i;buttons[n].setAttribute("aria-pressed",String(n===i));if(n!==i)item.card.classList.remove("active")});
}
function show(i,pin=false){
 if(i<0||i>=items.length)return;
 if(pinned&&!pin)return;
 win.clearTimeout(hoverTimer);
 select(i);const item=items[i];large.alt=item.img.alt||item.title;
 const src=item.img.getAttribute("src");if(large.getAttribute("src")!==src)large.src=src;
 mark.hidden=!item.specimen;updateLayout();
 pinned=pin;preview.hidden=false;preview.classList.toggle("is-pinned",pin);
 preview.setAttribute("aria-hidden",String(!pin));
 if(pin){opener=buttons[i];preview.setAttribute("role","dialog");preview.setAttribute("aria-modal","true");preview.setAttribute("aria-label",item.title);close.focus({preventScroll:true})}
}
items.forEach((item,i)=>{
 const {card,img,title}=item;
 const thumb=make("button","cc-hover-thumb");thumb.type="button";thumb.setAttribute("aria-label","Agrandir "+title);thumb.setAttribute("aria-pressed","false");
 const frame=make("span","cc-hover-frame"),mini=make("img");mini.alt="";mini.loading="lazy";mini.decoding="async";mini.draggable=false;mini.src=img.getAttribute("src");frame.append(mini);
 if(item.specimen)frame.append(make("span","cc-hover-specimen","SPÉCIMEN"));
 thumb.append(frame,make("span","",title));rail.append(thumb);buttons.push(thumb);
 const host=img.parentElement!==card&&img.parentElement.matches("button,a,picture")?img.parentElement:img;
 host.classList.add("cc-hover-media");card.classList.add("cc-hover-original");
 // Original media, text, payment links, data attributes and handlers stay in place.
 thumb.addEventListener("pointerenter",e=>{if(e.pointerType==="mouse"&&desktop.matches&&!pinned){win.clearTimeout(hoverTimer);hoverTimer=win.setTimeout(()=>show(i),90)}});
 thumb.addEventListener("pointerleave",()=>{if(!pinned)hide()});
 thumb.addEventListener("click",e=>{if(desktop.matches&&e.detail>0&&e.pointerType!=="touch"&&win.matchMedia("(hover:hover) and (pointer:fine)").matches){show(i)}else{show(i,true)}});
 thumb.addEventListener("focus",()=>{if(thumb.matches(":focus-visible")&&desktop.matches&&!pinned)show(i)});
 thumb.addEventListener("blur",()=>{if(!pinned)hide()});
 thumb.addEventListener("keydown",e=>{
  const step={ArrowDown:1,ArrowRight:1,ArrowUp:-1,ArrowLeft:-1}[e.key];
  const target=e.key==="Home"?0:e.key==="End"?items.length-1:step?Math.max(0,Math.min(items.length-1,i+step)):null;
  if(target===null)return;e.preventDefault();buttons[target].focus({preventScroll:true});buttons[target].scrollIntoView({block:"nearest",inline:"nearest"});if(!desktop.matches)select(target);
 });
});
rail.addEventListener("pointerleave",()=>{if(!pinned)hide()});
close.addEventListener("click",()=>hide(true));
doc.addEventListener("keydown",e=>{if(e.key==="Escape"&&!preview.hidden){e.preventDefault();hide(pinned)}else if(pinned&&e.key==="Tab"){e.preventDefault();close.focus()}});
main.prepend(rail);main.classList.add("cc-hover-gallery");grid.classList.add("cc-hover-originals");grid.dataset.ccReel="1";select(0);updateLayout();
win.addEventListener("resize",()=>{hide();updateLayout()},{passive:true});
win.addEventListener("scroll",()=>{updateLayout();if(rail.classList.contains("cc-rail-outside")&&!pinned)hide()},{passive:true});
win.addEventListener("pageshow",()=>{hide();updateLayout()});
}
if(document.readyState==="complete")initVitrineArtworkReel(document,window);else document.addEventListener("DOMContentLoaded",()=>initVitrineArtworkReel(document,window),{once:true});
