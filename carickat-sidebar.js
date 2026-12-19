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
