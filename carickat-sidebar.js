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
