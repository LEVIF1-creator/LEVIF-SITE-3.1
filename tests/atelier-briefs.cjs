const fs=require("node:fs"), assert=require("node:assert/strict"),vm=require("node:vm");
// npm install --prefix /tmp/levif-atelier-tests --ignore-scripts --no-audit --no-fund linkedom@0.18.12
// NODE_PATH=/tmp/levif-atelier-tests/node_modules node tests/atelier-briefs.cjs
const {DOMParser,parseHTML}=require("linkedom");
const path=require("node:path"), root=path.resolve(__dirname,"..");
const script=fs.readFileSync(root+"/assets/atelier-modeles.js","utf8"), mod={exports:{}};
vm.runInNewContext(script,{module:mod,DOMParser,URL,TextEncoder});
const a=mod.exports;
const flux=fs.readdirSync(root+"/flux/sites/sites").map(slug=>["flux", "flux/sites/sites/"+slug+"/index.html"]);
const yossi=fs.readdirSync(root+"/yossi/sites",{withFileTypes:true}).filter(ent=>ent.isDirectory()&&fs.existsSync(root+"/yossi/sites/"+ent.name+"/index.html")).map(ent=>ent.name).map(slug=>["yossi","yossi/sites/"+slug+"/index.html"]);
assert.equal(flux.length,100); assert.equal(yossi.length,4);
const base={brand:"Atelier & Création",headline:"Travail soigné",intro:"Projet préparé en local.",phone:"+33600000000",email:"contact+pro@example.fr",cta:"Prendre contact",accent:"#123456",legal:"Démonstration privée",city:"Guéret",index:false};
const ycss=fs.readFileSync(root+"/yossi/sites/modeles.css","utf8");
const ySubjects=new Set(), fluxTopics=new Set();
for(const [family,file] of [...flux,...yossi]){
 const source=fs.readFileSync(root+"/"+file,"utf8"), doc=parseHTML(source).document;
 const cards=[...doc.querySelectorAll(family==="yossi"?".samples .card":"#services li")].map(e=>({title:e.querySelector("h3").textContent,desc:"Un service concret.",url:""}));
 const model=a.modelFromPath("/"+file,family);
 const raw={...base,cards};
 const draft=a.encodeDraft(model,raw,cards.length);
 const recovered=a.decodeDraft(draft,model,cards.length);
 const out=a.exportPage(source,recovered,family,ycss,model.id);
 const d=parseHTML(out).document;
 assert.equal(d.querySelectorAll("script,form,iframe,link[href^='/']").length,0,file);
 assert.ok(d.querySelector(".levif-contact-brief"),file);
 assert.equal(d.querySelector("#contact a[href^='tel:']").getAttribute("href"),"tel:+33600000000",file);
 assert.equal((family==="yossi"?d.body:d.documentElement).style.getPropertyValue("--accent"),"#123456",file);
 const links=[...d.querySelectorAll(".levif-contact-brief a")];
 assert.equal(links.length,family==="flux"?Math.min(5,new Set(cards.map(c=>c.title.trim())).size):1,file);
 for(const link of links){
  const href=link.getAttribute("href"), [address,query]=href.split("?");
  assert.equal(address,"mailto:contact+pro@example.fr",file);
  const fields=new URLSearchParams(query);
  assert.deepEqual([...fields.keys()],["subject","body"],file);
  assert.ok(fields.get("body").includes("Atelier & Création"),file);
  if(family==="yossi")ySubjects.add(fields.get("subject"));
  else {assert.equal(fields.get("subject"),"Demande : "+link.textContent,file);fluxTopics.add(link.textContent);}
 }
 assert.equal(parseHTML(a.exportPage(source,{...raw,email:""},family,ycss,model.id)).document.querySelector(".levif-contact-brief"),null,file);
}
assert.equal(ySubjects.size,4);assert.ok(fluxTopics.size>100);
for(const [family,file] of [flux[0],yossi[1]]){
 const doc=parseHTML(fs.readFileSync(root+"/"+file,"utf8")).document;
 const env={document:doc,location:{pathname:"/"+file,search:"?atelier=1"},URLSearchParams,URL,DOMParser,TextEncoder};
 vm.runInNewContext(script,{window:env,URLSearchParams,URL,DOMParser,TextEncoder});
 const modal=doc.querySelector("dialog.la-modal");assert.ok(modal.hasAttribute("open"));
 const input=modal.querySelectorAll("input");
 for(const [name,value] of [["Nom","Atelier test"],["Titre","Travail soigné"],["E-mail","test@example.fr"]]){
   const label=[...modal.querySelectorAll("label")].find(l=>l.firstElementChild.textContent.startsWith(name));
   label.querySelector("input").value=value;
 }
 modal.querySelector("textarea").value="Présentation test.";
 const button=[...modal.querySelectorAll("button")].find(x=>x.textContent==="Afficher l’aperçu");
 modal.querySelector("iframe").scrollIntoView=()=>{};
 button.click();
 const iframe=modal.querySelector("iframe");
 const rendered=iframe.srcdoc;
 assert.ok(rendered?.includes("levif-contact-brief"),modal.querySelector(".la-status").textContent);
 assert.equal(iframe.hidden,false);
}
const odd=a.contactBriefs({...base,cards:[{title:"Art\r\n?bcc=x+y & #objet"}]},"flux","001-test")[0];
assert.deepEqual([...new URLSearchParams(odd.href.split("?")[1]).keys()],["subject","body"]);
assert.ok(!new URLSearchParams(odd.href.split("?")[1]).get("subject").includes("\n"));
console.log(JSON.stringify({models:flux.length+yossi.length,fluxTopics:fluxTopics.size,yossiJourneys:ySubjects.size,previewClicks:2}));
