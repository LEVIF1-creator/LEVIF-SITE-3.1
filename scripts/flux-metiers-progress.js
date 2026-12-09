/* Rebuild the FLUX progress section from verified lot metadata only. */
"use strict";
const fs=require("node:fs");
const path=require("node:path");
const START="<!-- FLUX-LOTS:START -->",END="<!-- FLUX-LOTS:END -->";
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function render(lots){
 if(!Array.isArray(lots)||!lots.length||lots.length>500)throw Error("Liste de lots invalide");
 const all=new Set();
 const newestIndex=lots.length-1;
 const blocks=lots.map((rows,i)=>{
  if(!Array.isArray(rows)||!rows.length||rows.length>30)throw Error("Lot invalide : "+(i+1));
  const html=rows.map(row=>{
   if(!Array.isArray(row)||row.length!==3||!row.every(x=>typeof x==="string"&&x.trim()===x&&x.length>0&&x.length<=180)||!(/^[A-Z][0-9]{4}$/).test(row[0]))throw Error("Fiche métier invalide");
   if(all.has(row[0]))throw Error("Métier déjà présent : "+row[0]);all.add(row[0]);
   return '<li data-rome="'+esc(row[0])+'"><span class="rome">'+esc(row[0])+'</span><h4><a href="/flux/metiers/fiches/'+row[0].toLowerCase()+'/">'+esc(row[1])+'</a></h4><p>'+esc(row[2])+'</p><p class="lot-status">20 systèmes · Python et Make</p></li>';
  }).join("\n");
  return '<details class="lot"'+(i===newestIndex?" open":"")+'><summary>Lot '+(i+1)+(i===newestIndex?' · Dernier ajout':'')+' <span>'+rows.length+' métiers</span></summary><ul>'+html+'</ul></details>';
 }).reverse();
 if(all.size>500)throw Error("Capacité du registre dépassée");
 const n=new Intl.NumberFormat("fr-FR");
 return START+'\n<section class="milestone lots-progress" aria-labelledby="lots-flux" data-metiers="'+all.size+'" data-systemes="'+all.size*20+'" data-variantes="'+all.size*40+'">\n<p class="eyebrow">Catalogue métier · Suivi des lots</p><h2 id="lots-flux">Les systèmes en développement</h2>\n'
 +'<p>Chaque métier a 20 systèmes adaptés à ses tâches. Chaque système a deux versions de recette : Python et Make.</p>\n<dl class="lots-totaux"><div><dt>Métiers couverts</dt><dd>'+n.format(all.size)+'</dd></div><div><dt>Systèmes distincts</dt><dd>'+n.format(all.size*20)+'</dd></div><div><dt>Versions de recette</dt><dd>'+n.format(all.size*40)+'</dd></div></dl>\n'
 +blocks[0]+'\n<p class="muted"><strong>État :</strong> les règles Python et les scripts préparés pour Make ont été testés localement sur données fictives. Les scénarios Make restent à monter ou importer puis valider sur la plateforme. Les packs ne sont pas proposés au téléchargement ni à l’achat ici.</p>\n'
 +blocks.slice(1).join('\n')+'\n</section>\n'+END;
}
function patch(page,lots){
 const start=page.indexOf(START),end=page.indexOf(END);
 if(start<0||end<=start||start!==page.lastIndexOf(START)||end!==page.lastIndexOf(END))throw Error("Balises de mise à jour absentes, ambiguës ou inversées");
 return page.slice(0,start)+render(lots)+page.slice(end+END.length);
}
if(require.main===module){
 const folder=path.join(__dirname,"..","flux","metiers");
 const list=JSON.parse(fs.readFileSync(path.join(folder,"lots.json"),"utf8"));
 const file=path.join(folder,"index.html");
 const before=fs.readFileSync(file,"utf8"),after=patch(before,list);
 if(process.argv.includes("--check")){
  if(before!==after){console.error("Page désynchronisée");process.exitCode=1;}
  else console.log("Suivi des lots synchronisé ("+list.length+" lots).");
 }else if(before!==after)fs.writeFileSync(file,after,"utf8");
}
module.exports={patch,render};
