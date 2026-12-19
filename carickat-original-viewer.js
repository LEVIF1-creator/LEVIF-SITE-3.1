/* CariCkat original viewer: no image rewriting, no network APIs, no commerce. */
(()=>{
"use strict";
if(!document.body.classList.contains("cc-studio"))return;
for(const img of document.querySelectorAll("img[data-cc-original-watch]")){
  const unavailable=()=>{
    if(img.hidden)return;
    const fallback=document.createElement("span");
    fallback.className="cc-original-unavailable";
    fallback.setAttribute("role","img");
    fallback.setAttribute("aria-label",img.alt+" — visuel original indisponible");
    fallback.textContent="Visuel original indisponible";
    const detail=document.createElement("small");
    detail.textContent=img.alt;
    fallback.append(detail);
    img.hidden=true;
    img.after(fallback);
  };
  img.addEventListener("error",unavailable,{once:true});
  if(img.complete&&!img.naturalWidth)unavailable();
}
const links=[...document.querySelectorAll("a[data-cc-art-viewer]")];
if(!links.length||typeof HTMLDialogElement==="undefined"||!HTMLDialogElement.prototype.showModal)return;
const dialog=document.createElement("dialog");
dialog.className="cc-original-dialog";
dialog.setAttribute("aria-labelledby","cc-original-title");
dialog.innerHTML='<div class="cc-original-bar"><h2 class="cc-original-title" id="cc-original-title"></h2><button type="button" class="cc-original-close" autofocus>Fermer</button></div><div class="cc-original-frame"><img class="cc-original-image" alt=""></div><div class="cc-original-controls"><button type="button" class="cc-original-prev" aria-label="Image précédente">Précédente</button><span class="cc-original-count" aria-live="polite"></span><button type="button" class="cc-original-next" aria-label="Image suivante">Suivante</button><a class="cc-original-file" target="_blank" rel="noopener noreferrer">Ouvrir le fichier original</a></div>';
document.body.append(dialog);
const title=dialog.querySelector(".cc-original-title"),image=dialog.querySelector(".cc-original-image"),close=dialog.querySelector(".cc-original-close"),prev=dialog.querySelector(".cc-original-prev"),next=dialog.querySelector(".cc-original-next"),count=dialog.querySelector(".cc-original-count"),file=dialog.querySelector(".cc-original-file");
let group=[],index=0,opener=null;
function show(i){
  index=(i+group.length)%group.length;
  const link=group[index],label=link.querySelector("img")?.alt||"Dessin original";
  title.textContent=label;
  image.alt=label;
  image.src=link.href;
  file.href=link.href;
  count.textContent=(index+1)+" / "+group.length;
  prev.hidden=next.hidden=group.length<2;
}
for(const link of links){
  link.setAttribute("aria-haspopup","dialog");
  link.addEventListener("click",event=>{
    if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    event.preventDefault();
    opener=link;
    group=links.filter(a=>a.dataset.ccArtViewer===link.dataset.ccArtViewer);
    show(group.indexOf(link));
    dialog.showModal();
    close.focus({preventScroll:true});
  });
}
close.addEventListener("click",()=>dialog.close());
prev.addEventListener("click",()=>show(index-1));
next.addEventListener("click",()=>show(index+1));
dialog.addEventListener("keydown",event=>{
  if(group.length<2)return;
  if(event.key==="ArrowLeft"||event.key==="ArrowRight"){
    event.preventDefault();
    show(index+(event.key==="ArrowRight"?1:-1));
  }
});
dialog.addEventListener("click",event=>{
  if(event.target!==dialog)return;
  const rect=dialog.getBoundingClientRect();
  if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();
});
dialog.addEventListener("close",()=>{image.removeAttribute("src");opener?.focus({preventScroll:true});opener=null;});
})();
