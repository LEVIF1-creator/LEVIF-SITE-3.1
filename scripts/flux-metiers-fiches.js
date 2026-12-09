/* Build static FLUX Métiers public pages from the reviewed catalogue metadata. */
"use strict";
const fs=require("node:fs"),path=require("node:path");
const BASE="/flux/metiers/";
const START="<!-- FLUX-FINDER:START -->",END="<!-- FLUX-FINDER:END -->";
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const codeRE=/^[A-Z][0-9]{4}$/;
const groups={D:"Commerce et vente",E:"Langues et industries graphiques",F:"Construction et ingénierie",G:"Tourisme et restauration",I:"Maintenance et interventions",J:"Administration en officine",M:"Administration et numérique",N:"Transport et logistique"};
const aliases={D1438:"commerce en ligne ecommerçant ecommerce boutique numérique",D1301:"épicier épicière alimentation générale magasin supérette",D1401:"assistant administratif commercial secrétaire commerciale",G1402:"directeur directrice hôtel restaurant établissement hôtelier",N1209:"logisticien technicien stock approvisionnement",N1308:"responsable expédition distribution chef quai colis",D1432:"conseiller relation client sav service après vente",D1437:"vendeur automobiles concessionnaire négociant véhicule",E1120:"traducteur coordinatrice traduction chef de projet linguistique",F1101:"architecte architecture bureau d’études",F1201:"conducteur conductrice travaux chantier bâtiment",G1304:"agent voyage tourisme réservation",D1234:"loueur location matériel véhicules loisirs",D1441:"technico commercial nautisme vendeur bateau plaisance",D1502:"chef de rayon alimentation distribution",D1513:"responsable rayon frais distribution alimentaire",F1205:"directeur directrice travaux chantier bâtiment",G1401:"adjoint adjointe assistant direction hôtel restaurant",G1411:"directeur directrice hôtel hôtellerie",G1413:"directeur directrice restaurant restauration",M1826:"ingénieur ingénieure supervision informatique datacenter centre données",M1864:"product owner responsable produit agile backlog",F1145:"ingénieur ingénieure génie maritime naval civil",D1213:"vendeur vendeuse grossiste foyer maison équipement",D1225:"responsable institut beauté esthéticienne",D1424:"conseiller conseillère vendeur vendeuse domicile commercial",D1431:"assistant assistante achat achats acheteur approvisionnement",E1308:"technicien technicienne industrie graphique imprimerie prépresse",F1206:"chef cheffe équipe bâtiment chantier",G1410:"directeur directrice restauration réseau restauration multisite",G1808:"chef barman barmaid bar service boissons",I1206:"chef cheffe mobilier urbain publicitaire intervention",J1307:"préparateur préparatrice pharmacie officine administration",M1212:"gestionnaire lits hôpital gestion administrative",M1616:"auxiliaire auto-école école de conduite gestion permis",M1867:"responsable systèmes information chef service informatique DSI",N1301:"responsable logistique chaîne approvisionnement supply chain",N1306:"coordonnateur coordinatrice logistique humanitaire administration",N4114:"conducteur livreur avitailleur carburant bureau administratif",N4201:"responsable agence transport routier marchandises",G1404:"responsable établissement restauration collective cantine",H1403:"ordonnancement production encours fabrication",A1424:"pisciculture administratif bureau",D1220:"gerant gerante salon coiffeur coiffeuse coiffure",D1224:"location loueur chantier devis engins materiel",D1252:"chef equipe vente pieces accessoires vehicules automobile",D1510:"chef cheffe secteur grande distribution magasin rayon",E1117:"evenementiel evenements particuliers prestataire brief",E1124:"social media manager reseaux sociaux community manager contenu",E1209:"labo laboratoire photographique photo tirages impressions",E1402:"media planneur planneuse planification campagne",F1106:"ingenieur ingenieure etudes prix btp chiffrage bordereau",F1120:"economiste economie construction budget estimation",F1134:"domoticien domoticienne domotique dossiers demandes devis",G1305:"assistant cheffe chef produit tourisme catalogue voyage saisons",G1415:"gerant gerante gite gites chambre hotes hebergement",G1706:"chef cheffe reception hotellerie hotel accueil arrivee",G1806:"chef sommelier sommeliere sommellerie cave administrative",H2210:"tonnelier tonneliere tonnellerie atelier commandes",I1116:"responsable exploitation stationnement parking abonnements",I1633:"agent agente maintenance nautique atelier administratif",K2302:"responsable collecte dechets bureau registres",M1302:"responsable pme entreprise direction gestion tpe budget",M1618:"agent agente liaison courrier interne service postal",N1207:"chef cheffe groupe affretement demande contrats enveloppes",N3201:"responsable exploitation transport maritime dossiers declaratifs",N4123:"conducteur conductrice livreur livreuse installateur installatrice livraison",G1414:"directeur directrice exploitation site divertissement loisirs",K1601:"documentaliste documentation archives fonds",B1612:"concepteur conceptrice bijouterie joaillerie numerique",D1223:"conseiller conseillere vente pieces accessoires auto comptoir",D1414:"responsable zone internationale export commercial",D1418:"technico commercial commerciale produits bois",D1430:"conseiller vendeuse vendeur vehicules loisirs camping car",D1434:"conseiller conseillere commercial moto motocycles",E1108:"traducteur traductrice traduction relecture glossaire",E1109:"directeur directrice direction communication",E1113:"responsable ecommerce commerce boutique en ligne",F1139:"decorateur decoratrice decoration interieur",F1140:"concepteur conceptrice agencement amenagement",F1141:"ingenieur ingenieure etudes conception electrique civil",F1504:"charpentier charpentiere marine charpente navale civile",F1610:"installateur installatrice mainteneur mainteneuse solaire photovoltaique",G1102:"charge chargee promotion touristique tourisme",G1108:"directeur directrice pays accueil touristique office tourisme",G1802:"maitre maitresse hotel salle restauration service",G1805:"gerant gerante cafe gestion",H1228:"chef cheffe groupe projeteur projeteuse etudes electricite electronique",I1104:"ingenieur ingenieure infrastructures telecom reseaux mobiles administratif",I1117:"chef cheffe atelier apres vente sav cycles",I1327:"secretariat atelier dossiers administratifs",I1403:"technicien technicienne datacenter documentation",M1621:"assistant assistante administratif administrative multilingue bilingue secrétaire"};
function readRows(lots,systems){
 if(!Array.isArray(lots)||!systems||Object.getPrototypeOf(systems)!==Object.prototype)throw Error("Registre invalide");
 const seen=new Set(),rows=[];
 for(const lot of lots)for(const item of lot){
  if(!Array.isArray(item)||item.length!==3)throw Error("Entrée métier invalide");
  const [code,name,desc]=item;
  if(!codeRE.test(code)||seen.has(code)||typeof name!=="string"||!name.trim()||typeof desc!=="string")throw Error("Métier invalide : "+code);
  seen.add(code);const cards=Object.hasOwn(systems,code)?systems[code]:[];
  if(!Array.isArray(cards)||cards.length>20)throw Error("Liste systèmes invalide : "+code);
  const titles=new Set();
  for(const s of cards){
   if(!s||typeof s.title!=="string"||typeof s.benefit!=="string"||!s.title.trim()||!s.benefit.trim()||s.title.length>180||s.benefit.length>500||/libfile_|https?:\/\/|\.zip\b/i.test(s.title+" "+s.benefit)||titles.has(s.title.trim().toLowerCase()))throw Error("Titre ou bénéfice non publiable : "+code);
   titles.add(s.title.trim().toLowerCase());
  }
  rows.push({code,name,desc,cards});
 }
 if(Object.keys(systems).some(k=>!seen.has(k)))throw Error("Métadonnée sans métier");
 return rows;
}
const fileURL=code=>BASE+"fiches/"+code.toLowerCase()+"/";
function listing(rows){
 const sorted=[...rows].sort((a,b)=>a.name.localeCompare(b.name,"fr"));
 const sectors=[...new Set(sorted.map(r=>r.code[0]))].sort();
 const options=sectors.map(k=>'<option value="'+esc(k)+'">'+esc(groups[k]||k)+'</option>').join("");
 const detailCount=rows.reduce((a,r)=>a+r.cards.length,0);
 const list=sorted.map(r=>'<li data-metier="'+r.code+'" data-sector="'+r.code[0]+'" data-alias="'+esc(aliases[r.code]||"")+'"><a href="'+fileURL(r.code)+'"><strong>'+esc(r.name)+'</strong><small>'+r.code+' · '+(r.cards.length?r.cards.length+' fiches en recette':'Fiches à compléter')+'</small><small>'+esc(r.desc)+'</small></a></li>').join("\n");
 return START+'\n<section class="milestone" id="trouver-metier" aria-labelledby="titre-trouver"><p class="eyebrow">Catalogue par métier</p><h2 id="titre-trouver">Trouvez votre métier</h2><p>Trouvez les automatisations conçues pour votre métier. Comparez les versions Python et Make, actuellement en recette.</p><form role="search" aria-label="Recherche des métiers"><div class="metier-controls"><div><label for="metier-search">Votre métier, activité ou code ROME</label><input id="metier-search" type="search" placeholder="Ex. logistique, restaurant, D1401…" maxlength="100" autocomplete="off"></div><div><label for="metier-secteur">Secteur</label><select id="metier-secteur"><option value="">Tous les secteurs</option>'+options+'</select></div></div><div class="metier-quick"><a id="voir-metiers" href="#tous-les-metiers">Tous les métiers</a><button type="button" class="metier-button" hidden>Effacer la recherche</button></div></form><p class="metier-status">'+rows.length+' métiers référencés · '+new Intl.NumberFormat("fr-FR").format(detailCount)+' fiches documentées · 0 pack métier en vente.</p><p class="metier-status" role="status" aria-live="polite"></p><h3 id="tous-les-metiers">Métiers référencés</h3><p id="metier-vide" hidden>Aucun métier ne correspond. Vérifiez le terme ou essayez un autre secteur.</p><ul class="occupations">'+list+'</ul><button id="metiers-plus" class="metier-button" type="button" hidden>Afficher plus de métiers</button></section>\n'+END;
}
function patch(page,rows){
 const i=page.indexOf(START),j=page.indexOf(END);
 if(i<0||j<=i||page.lastIndexOf(START)!==i||page.lastIndexOf(END)!==j)throw Error("Balises catalogue invalides");
 return page.slice(0,i)+listing(rows)+page.slice(j+END.length);
}
function occupation(row){
 const {code,name,desc,cards}=row;const title=esc(name)+" | FLUX Métiers";
 const block=cards.map((s,i)=>{
  const id="systeme-"+String(i+1).padStart(2,"0");
  return '<li id="'+id+'"><h3>'+esc(s.title)+'</h3><p>'+esc(s.benefit)+'</p><p class="system-meta"><span>Python · testé localement</span><span>Make · script testé localement</span></p><a class="system-anchor" href="#'+id+'">Lien vers ce système</a></li>';
 }).join("\n");
 const robots=cards.length?"":"<meta name=\"robots\" content=\"noindex,follow\">";
 return '<!doctype html>\n<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+title+'</title><meta name="description" content="'+esc(desc)+'"><link rel="canonical" href="https://levif-art.fr'+fileURL(code)+'">'+robots+'<link rel="stylesheet" href="/flux/metiers/fiches.css?v=1"></head><body class="occupation-page"><main class="occupation-shell"><nav class="occupation-crumb" aria-label="Navigation du catalogue"><a href="/flux/metiers/#trouver-metier">Trouvez votre métier</a><a href="/flux/metiers/#tous-les-metiers">Tous les métiers</a><a href="/flux/index.html">Catalogue FLUX</a></nav><header class="occupation-head"><p class="occupation-kicker">FLUX Métiers · '+code+'</p><h1>'+esc(name)+'</h1><p>'+esc(desc)+'</p><p class="occupation-status">En développement · '+cards.length+' fiche'+(cards.length===1?"":"s")+' documentée'+(cards.length===1?"":"s")+' sur 20</p><p>Les essais sont locaux, sur données fictives. Les scénarios Make restent à monter ou importer, puis à vérifier dans Make. Aucun achat ni téléchargement pour ces systèmes.</p></header><section aria-labelledby="systemes"><h2 id="systemes">Les systèmes du métier</h2>'+(!cards.length?'<p>La description des systèmes est en cours de vérification. Revenez plus tard pour voir les fiches.</p>':'<ul class="systems">'+block+'</ul>')+'</section><footer class="occupation-foot"><a href="/flux/metiers/#tous-les-metiers">Revenir à tous les métiers</a></footer></main></body></html>\n';
}
if(require.main===module){
 const folder=path.join(__dirname,"..","flux","metiers");
 const read=n=>JSON.parse(fs.readFileSync(path.join(folder,n),"utf8"));
 const rows=readRows(read("lots.json"),read("systems.json"));
 const check=process.argv.includes("--check");
 function output(relative,content){
  const filename=path.join(folder,relative);
  if(check){if(!fs.existsSync(filename)||fs.readFileSync(filename,"utf8")!==content)throw Error("À régénérer : "+relative);}
  else{fs.mkdirSync(path.dirname(filename),{recursive:true});fs.writeFileSync(filename,content,"utf8");}
 }
 output("index.html",patch(fs.readFileSync(path.join(folder,"index.html"),"utf8"),rows));
 for(const row of rows)output("fiches/"+row.code.toLowerCase()+"/index.html",occupation(row));
 console.log(rows.length+" métiers · "+rows.reduce((n,r)=>n+r.cards.length,0)+" fiches publiques");
}
module.exports={readRows,listing,patch,occupation};
