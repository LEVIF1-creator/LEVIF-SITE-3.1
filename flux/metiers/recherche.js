/* Recherche locale FLUX Métiers : aucune télémétrie, aucune requête. */
"use strict";
(() => {
 const panel=document.querySelector("#trouver-metier"), form=panel?.querySelector("form");
 if(!form)return;
 const input=form.querySelector("[type=search]"), region=form.querySelector("select"), reset=form.querySelector("button");
 const items=[...panel.querySelectorAll("li[data-metier]")],list=panel.querySelector(".occupations");
 const status=panel.querySelector("[role=status]"), more=panel.querySelector("#metiers-plus"), empty=panel.querySelector("#metier-vide");
 const norm=s=>s.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
 const near=(a,b)=>{
  if(Math.abs(a.length-b.length)>1)return false;
  if(a.length===b.length){
   const f=[...a].findIndex((c,i)=>b[i]!==c);
   if(f>=0&&f<a.length-1&&a[f]===b[f+1]&&a[f+1]===b[f]&&a.slice(f+2)===b.slice(f+2))return true;
  }
  let i=0,j=0,n=0;
  while(i<a.length&&j<b.length){
   if(a[i]===b[j]){i++;j++;continue;}
   if(++n>1)return false;
   if(a.length>=b.length)i++;
   if(b.length>=a.length)j++;
  }
  return n+(a.length-i)+(b.length-j)<=1;
 };
 const indexed=items.map(el=>({el,sector:el.dataset.sector, key:norm([...el.querySelectorAll("strong,small")].map(x=>x.textContent).join(" ")+" "+el.dataset.metier+" "+el.dataset.alias).split(" ")}));
 const stop=new Set(["de","d","du","des","le","la","les","un","une","en","et"]);
 let limit=location.hash==="#tous-les-metiers"?Infinity:18;
 function render(){
  const terms=norm(input.value.slice(0,100)).split(" ").filter(t=>t&&!stop.has(t));
  let hits=0;
  for(const rec of indexed){
   const match=(!region.value||region.value===rec.sector)&&terms.every(t=>rec.key.some(w=>w.startsWith(t)||(!/\d/.test(t)&&t.length>=5&&w.length>=4&&near(t,w))));
   rec.el.hidden=!match||++hits>limit;
  }
  list.hidden=!hits;
  empty.hidden=hits!==0;
  more.hidden=hits<=limit;
  reset.hidden=!input.value&&!region.value;
  status.textContent=hits===1?"1 métier trouvé":hits+" métiers trouvés";
 }
 form.addEventListener("submit",e=>{e.preventDefault();limit=18;render()});
 for(const type of ["input","change"])form.addEventListener(type,()=>{limit=18;render()});
 reset.addEventListener("click",()=>{input.value="";region.value="";limit=18;render();input.focus()});
 more.addEventListener("click",()=>{limit+=18;render()});
 const all=()=>{input.value="";region.value="";limit=Infinity;render()};
 panel.querySelector("#voir-metiers").addEventListener("click",all);
 addEventListener("hashchange",()=>{if(location.hash==="#tous-les-metiers")all()});
 render();
})();