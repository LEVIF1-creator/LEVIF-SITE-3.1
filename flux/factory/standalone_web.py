"""Independent, configurable public estimation site. No external service or sale."""
import base64,hashlib,json,shutil,subprocess,zipfile
from pathlib import Path
from standalone_format import current_digest

KIND="quote_site"
GENERATOR="standalone_site"
DIRECTORY="standalone-sites"
VALIDATOR="quote-site-v1-node-exact-1"
TITLE="Site configurable d’estimation de prestations"
DESCRIPTION=("Configurer localement une vitrine et les prestations à prix indicatifs, puis produire un index.html autonome à héberger chez le client. "
    "Les visiteurs ajustent les quantités, obtiennent le calcul exact en centimes et téléchargent une demande d’estimation non transmise. "
    "Sans commande, paiement, formulaire envoyé ni calcul fiscal ; la validation des tarifs et du devis reste au professionnel.")
CONTRACT={"kind":KIND}
CANONICAL=json.dumps(CONTRACT,sort_keys=True,separators=(",",":"))
IDENTITY=hashlib.sha256(CANONICAL.encode()).hexdigest()
SKU="FLUX-WEB-INNOV-"+IDENTITY.upper()
INPUTS=["brand","intro","service_id","service_label","declared_unit_price_cents","maximum_quantity","visitor_quantity","local_note"]
OUTPUTS=["configured_index_html","exact_line_totals_cents","indicative_total_cents","portable_unsubmitted_request"]
CHECKS=["exact_archive","local_csp","static_control_labels","independent_arithmetic","strict_configuration","strict_quantities","draft_export_disabled","escaped_configuration","portable_request","configuration_export"]
CASES=14
SAMPLE={"schema":1,"draft":True,"brand":"EXEMPLE FICTIF – configurer","intro":"Configuration d’illustration : remplacez ces informations avant d’héberger le site.",
        "services":[{"id":"s1","label":"Prestation exemple","unit_cents":1299,"max_quantity":10},{"id":"s2","label":"Option exemple","unit_cents":500,"max_quantity":5}]}
ENGINE=r'''"use strict";
(() => {
  const keys=(o,ks)=>o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===ks.length&&ks.every(k=>Object.hasOwn(o,k));
  const text=(s,n,empty=false)=>typeof s==="string"&&s.length<=n&&s===s.trim()&&(empty||s.length>0)&&!/[\u0000-\u001f\u007f]/.test(s);
  function config(v){
    if(!keys(v,["schema","draft","brand","intro","services"])||v.schema!==1||typeof v.draft!=="boolean"||
      !text(v.brand,80)||!text(v.intro,200,true)||!Array.isArray(v.services)||v.services.length<1||v.services.length>30||
      (!v.draft&&/^EXEMPLE FICTIF\b/i.test(v.brand)))throw Error("Configuration invalide.");
    const seen=new Set();
    for(const s of v.services){
      if(!keys(s,["id","label","unit_cents","max_quantity"])||typeof s.id!=="string"||!/^s[1-9][0-9]{0,3}$/.test(s.id)||seen.has(s.id)||
        !text(s.label,100)||!Number.isInteger(s.unit_cents)||s.unit_cents<0||s.unit_cents>99999999||
        !Number.isInteger(s.max_quantity)||s.max_quantity<1||s.max_quantity>1000)throw Error("Prestation invalide ou identifiant en double.");
      seen.add(s.id);
    }
    const raw=JSON.stringify(v);if(new TextEncoder().encode(raw).length>65536)throw Error("Configuration limitée à 64 Kio.");
    return JSON.parse(raw);
  }
  function parseConfig(raw){if(typeof raw!=="string"||new TextEncoder().encode(raw).length>65536)throw Error("Configuration trop volumineuse.");return config(JSON.parse(raw));}
  function price(raw){if(typeof raw!=="string"||!/^(?:0|[1-9][0-9]{0,5})(?:[,.][0-9]{1,2})?$/.test(raw))throw Error("Prix en euros invalide (0 à 999999,99).");
    const [whole,frac=""]=raw.replace(",",".").split(".");return Number(BigInt(whole)*100n+BigInt(frac.padEnd(2,"0")));}
  function format(cents){if(!Number.isSafeInteger(cents)||cents<0)throw Error("Montant invalide.");const n=BigInt(cents);
    return (n/100n).toString()+","+(n%100n).toString().padStart(2,"0")+" €";}
  function quantity(raw,max){if(typeof raw!=="string"||!/^(?:0|[1-9][0-9]{0,3})$/.test(raw))throw Error("Quantité entière attendue.");
    const value=Number(raw);if(value>max)throw Error("Quantité au-delà de la limite.");return value;}
  function estimate(v,selected,note=""){
    const cfg=config(v);
    if(!keys(selected,cfg.services.map(s=>s.id))||!text(note,200,true))throw Error("Sélection ou note invalide.");
    const lines=[];let total=0n;
    for(const s of cfg.services){const units=quantity(selected[s.id],s.max_quantity);if(!units)continue;const line=BigInt(s.unit_cents)*BigInt(units);total+=line;
      lines.push({id:s.id,label:s.label,quantity:units,unit_cents:s.unit_cents,total_cents:Number(line)});}
    return {schema:1,brand:cfg.brand,currency:"EUR",lines,total_cents:Number(total),note,estimate_only:true,transmitted:false,ready:!cfg.draft&&lines.length>0};
  }
  function request(v,selected,note){const q=estimate(v,selected,note);if(!q.ready)throw Error("Le site doit être configuré et une quantité sélectionnée.");delete q.ready;return q;}
  function configured(v,confirm){if(confirm!==true)throw Error("Confirmer l’identité et les tarifs réels avant export.");
    const safe=config({...config(v),draft:false});return safe;}
  function embed(v){return JSON.stringify(config(v)).replace(/</g,"\\u003c").replace(/>/g,"\\u003e").replace(/&/g,"\\u0026");}
  function renderSite(template,v,confirm){
    const mark="__"+"CONFIG_DATA__";
    if(typeof template!=="string"||template.split(mark).length!==2)throw Error("Modèle de site invalide.");
    return template.replace(mark,()=>embed(configured(v,confirm)));
  }
  globalThis.FluxQuote=Object.freeze({config,parseConfig,price,format,quantity,estimate,request,configured,embed,renderSite});
})();'''
SITE_UI=r'''"use strict";
(() => {
const E=globalThis.FluxQuote,$=id=>document.getElementById(id);
let cfg=null;
function status(s){$("status").textContent=s;}
function collect(){const out={};for(const item of cfg.services)out[item.id]=$("qty-"+item.id).value;return out;}
function recompute(){
  $("download").disabled=true;$("total").textContent="—";
  for(const item of cfg.services)$("line-"+item.id).textContent="—";
  try{
    const q=E.estimate(cfg,collect(),$("note").value.trim());
    for(const item of cfg.services){const line=q.lines.find(l=>l.id===item.id);$("line-"+item.id).textContent=E.format(line?line.total_cents:0);}
    $("total").textContent=E.format(q.total_cents);$("download").disabled=!q.ready;
    status(cfg.draft?"Site d’illustration : le professionnel doit configurer le site avant export.":!q.lines.length?"Sélectionnez au moins une quantité.":"Estimation indicative, aucun accord ni envoi.");
  }catch(e){status(e.message||"Sélection invalide.");}
}
try{
  cfg=E.parseConfig($("site-config").content.textContent);document.title=cfg.brand+" – Estimation";
  $("brand").textContent=cfg.brand;$("intro").textContent=cfg.intro;$("draft").hidden=!cfg.draft;
  for(const item of cfg.services){
    const card=document.createElement("section");card.className="service";
    const title=document.createElement("h2");title.textContent=item.label;card.append(title);
    const unit=document.createElement("p");unit.textContent=E.format(item.unit_cents)+" / unité (tarif déclaré)";card.append(unit);
    const label=document.createElement("label");label.textContent="Quantité (0 à "+item.max_quantity+")";label.htmlFor="qty-"+item.id;
    const input=document.createElement("input");input.type="number";input.min="0";input.max=String(item.max_quantity);input.step="1";input.inputMode="numeric";input.id="qty-"+item.id;input.value="0";
    input.setAttribute("aria-label","Quantité : "+item.label);input.addEventListener("input",recompute);label.append(input);card.append(label);
    const line=document.createElement("p");line.textContent="Montant estimé : ";const result=document.createElement("strong");result.id="line-"+item.id;line.append(result);card.append(line);$("services").append(card);
  }
  $("note").addEventListener("input",recompute);
  $("reset").addEventListener("click",()=>{for(const item of cfg.services)$("qty-"+item.id).value="0";$("note").value="";recompute();});
  $("download").addEventListener("click",()=>{try{
    const q=E.request(cfg,collect(),$("note").value.trim()),blob=new Blob([JSON.stringify(q,null,2)],{type:"application/json;charset=utf-8"}),url=URL.createObjectURL(blob);
    const a=document.createElement("a");a.href=url;a.download="demande-estimation.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    status("Fichier préparé. Aucune transmission : remettez-le au professionnel par le canal convenu.");
  }catch(e){$("download").disabled=true;status(e.message||"Export refusé.");}});
  recompute();
}catch{$("reset").disabled=true;$("note").disabled=true;$("download").disabled=true;status("Configuration du site invalide ; aucune estimation ni demande disponible.");}
})();'''
STYLE="""*{box-sizing:border-box}body{margin:0;background:#f7f8fb;color:#17233d;font:16px/1.5 system-ui,sans-serif}
main{max-width:980px;margin:auto;padding:20px}header{margin-bottom:20px}h1{font-size:clamp(1.7rem,5vw,2.4rem);line-height:1.15}section,.service{background:white;border:1px solid #d5deed;border-radius:12px;padding:16px;margin:12px 0}
label{display:block;font-weight:600;margin:8px 0}input:not([type=checkbox]),textarea,button{font:inherit;min-height:44px;width:100%;margin-top:4px;padding:8px;border:1px solid #607493;border-radius:6px}button{background:#154c94;color:white;font-weight:700;cursor:pointer}button:disabled{background:#e5e9f1;color:#384b68;cursor:default}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid #b43c15;outline-offset:2px}.row{display:flex;flex-wrap:wrap;gap:8px}.row>*{flex:1 1 200px}#draft{background:#fff0d6;padding:12px;color:#523009;font-weight:600}#total{font-size:1.7rem}#status{min-height:1.5em;font-weight:600}small{display:block;color:#344a67}"""
SITE_HTML="""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src '__SCRIPT__'; style-src '__STYLE__'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<meta name="description" content="Estimation indicative de prestations selon leurs quantités."><title>Estimation indicative</title><style>__CSS__</style></head>
<body><main><header><p>Prestations · Estimation indicative</p><h1 id="brand">Configuration en attente</h1><p id="intro"></p><p id="draft" hidden>EXEMPLE FICTIF : aucune offre ou demande réelle. Configurer le site avant publication.</p>
<p>Les tarifs sont fournis par le professionnel. Le site ne calcule pas la fiscalité et ne confirme pas la disponibilité, une commande, un paiement ou un devis contractuel.</p></header>
<div id="services" aria-label="Prestations"></div><section aria-label="Votre estimation"><label for="note">Note de projet facultative (sans données personnelles ni secrets)</label><input id="note" maxlength="200">
<p>Total estimatif : <strong id="total" aria-live="polite">—</strong></p><p id="status" role="status" aria-live="polite"></p>
<div class="row"><button id="download" type="button" disabled>Télécharger ma demande non transmise</button><button id="reset" type="button">Réinitialiser les quantités</button></div>
<small>Ce téléchargement est un fichier JSON local à remettre au professionnel. Aucune transmission automatique. Une validation humaine des tarifs et conditions est nécessaire.</small></section></main>
<template id="site-config">__CONFIG_DATA__</template><script>__JS__</script></body></html>"""
CONFIG_UI=r'''"use strict";
(() => {
const E=globalThis.FluxQuote,$=id=>document.getElementById(id);
const template=new TextDecoder().decode(Uint8Array.from(atob("__TEMPLATE_BASE64__"),c=>c.charCodeAt(0)));
let generation=0;
function status(s){$("status").textContent=s;}
function addRow(initial=null){
  if($("rows").children.length>=30){status("Maximum 30 prestations.");return;}
  const used=new Set(Array.from($("rows").children,x=>x.dataset.id));let next=1;while(used.has("s"+next))next++;
  const ident=initial?initial.id:"s"+next;
  const row=document.createElement("section");row.dataset.id=ident;
  const control=(name,caption,value,type="text")=>{const label=document.createElement("label");label.textContent=caption;const input=document.createElement("input");input.type=type;input.id=name+"-"+ident;input.value=value;input.setAttribute("aria-label",caption+" : prestation "+ident);
    label.append(input);row.append(label);return input;};
  control("service-label","Libellé",initial?initial.label:"").maxLength=100;
  const price=control("service-price","Prix déclaré en euros",initial?E.format(initial.unit_cents).replace(" €",""):"");price.inputMode="decimal";
  const max=control("service-max","Quantité maximale",initial?String(initial.max_quantity):"1","number");max.min="1";max.max="1000";max.step="1";
  const remove=document.createElement("button");remove.type="button";remove.textContent="Retirer cette prestation";remove.setAttribute("aria-label","Retirer la prestation "+ident);
  remove.addEventListener("click",()=>{row.remove();generation++;$("confirm").checked=false;$("add-service").focus();});row.append(remove);$("rows").append(row);
}
function collect(){
  const services=Array.from($("rows").children).map(row=>{const id=row.dataset.id,n=$("service-max-"+id).value;
    if(!/^[1-9][0-9]{0,3}$/.test(n))throw Error("Maximum de quantité invalide.");
    return {id,label:$("service-label-"+id).value.trim(),unit_cents:E.price($("service-price-"+id).value.trim()),max_quantity:Number(n)};});
  return E.config({schema:1,draft:true,brand:$("brand").value.trim(),intro:$("intro").value.trim(),services});
}
function download(name,data,type){const url=URL.createObjectURL(new Blob([data],{type})),a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
$("add-service").addEventListener("click",()=>{addRow();generation++;$("confirm").checked=false;});
document.addEventListener("input",()=>{generation++;$("confirm").checked=false;});
$("confirm").addEventListener("input",e=>{e.stopPropagation();generation++;});
$("save-config").addEventListener("click",()=>{try{download("configuration-estimation.json",JSON.stringify(collect(),null,2),"application/json;charset=utf-8");status("Configuration JSON sauvegardée localement.");}catch(e){status(e.message||"Configuration refusée.");}});
$("build-site").addEventListener("click",()=>{try{
  const rendered=E.renderSite(template,collect(),$("confirm").checked);
  download("index.html",rendered,"text/html;charset=utf-8");status("index.html préparé. Ouvrez-le pour vérifier puis hébergez uniquement ce fichier après votre validation.");
}catch(e){status(e.message||"Configuration refusée.");}});
$("import-config").addEventListener("change",async()=>{const f=$("import-config").files[0],ticket=generation;$("import-config").value="";if(!f)return;status("Lecture de la configuration…");
  if(f.size>65536){status("Configuration trop volumineuse.");return;}
  try{const cfg=E.parseConfig(new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer()));
    if(ticket!==generation){status("Configuration modifiée pendant la lecture : import annulé.");return;}
    if(!confirm("Remplacer la configuration actuelle ?"))return;
    if(ticket!==generation)return;
    $("brand").value=cfg.brand;$("intro").value=cfg.intro;$("rows").replaceChildren();
    for(const s of cfg.services)addRow(s);$("confirm").checked=false;generation++;status("Configuration restaurée ; vérifier les tarifs avant génération.");
  }catch{status("Configuration invalide ; valeurs actuelles conservées.");}});
addRow();
})();'''
CONFIG_HTML="""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src '__SCRIPT__'; style-src '__STYLE__'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<title>LEVIF FLUX – Configurer mon site d’estimation</title><style>__CSS__</style></head>
<body><main><header><p>LEVIF / FLUX · Configuration locale</p><h1>Configurer mon site d’estimation</h1><p>Renseignez votre vraie identité et vos tarifs indicatifs. Il n’y a ni paiement ni transmission automatique. Vous hébergerez uniquement le fichier index.html produit, après vérification.</p></header>
<section><label for="brand">Nom réel de votre activité</label><input id="brand" maxlength="80"><label for="intro">Présentation (facultative)</label><textarea id="intro" maxlength="200"></textarea></section>
<div id="rows" aria-label="Prestations"></div><button id="add-service" type="button">Ajouter une prestation</button>
<section><h2>Vérifier et exporter</h2><label><input id="confirm" type="checkbox"> Je confirme que l’identité et les tarifs correspondent à mon activité et que le site reste une estimation indicative.</label>
<button id="build-site" type="button">Générer mon index.html</button><button id="save-config" type="button">Sauvegarder la configuration JSON</button>
<label for="import-config">Importer une configuration JSON</label><input id="import-config" type="file" accept=".json,application/json"><p id="status" role="status" aria-live="polite"></p></section>
</main><script>__JS__</script></body></html>"""
README=("LEVIF FLUX — "+TITLE+"\nDécompressez l’archive. Double-cliquez START.bat sous Windows ou ouvrez CONFIGURER.html dans votre navigateur. "
        "Renseignez votre identité, une présentation, de 1 à 30 prestations et les tarifs réels en euros, avec quantité maximale 1 à 1000. Confirmez puis cliquez Générer mon index.html. "
        "Vérifiez le fichier produit avant de l’héberger. L’index.html fourni dans l’archive est un aperçu fictif ; aucune demande réelle n’est exportable depuis cet aperçu. "
        "Le configurateur exporte aussi un JSON de configuration local, réimportable. Ne publiez ni cette sauvegarde ni CONFIGURER.html : seul votre index.html généré est destiné aux visiteurs. "
        "Aucun serveur de calcul, compte, dépendance, clé API, formulaire envoyé, achat ou paiement nécessaire. Un hébergement statique reste à votre charge. "
        "Les visiteurs obtiennent un calcul indicatif exact et une demande JSON non transmise ; ils doivent vous la remettre par un canal convenu séparément. "
        "Le site ne calcule pas la fiscalité ni les disponibilités et n’est pas un devis contractuel ; ajoutez et vérifiez les informations commerciales/légales adaptées à votre activité avant publication. "
        "Candidate technique ; licence et qualification commerciale non acquises.\n")
NODE_HARNESS=r'''const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");const ctx=vm.createContext({TextEncoder});
vm.runInContext(fs.readFileSync(0,"utf8"),ctx);
const E=ctx.FluxQuote,eq=(x,y)=>assert.equal(JSON.stringify(x),JSON.stringify(y));
const cfg={schema:1,draft:false,brand:"Atelier test",intro:"",services:[{id:"s1",label:"Contrôle",unit_cents:1299,max_quantity:10},{id:"s2",label:"Option",unit_cents:500,max_quantity:5}]};
eq(E.config(cfg),cfg); // 1
assert.equal(E.price("12,99"),1299);assert.equal(E.price("12.9"),1290);assert.equal(E.price("0"),0);assert.equal(E.format(1),"0,01 €"); // 2
for(const x of ["1e3","-1","1.999","0001"," 2","9999999"])assert.throws(()=>E.price(x)); // 3
assert.equal(E.estimate(cfg,{s1:"2",s2:"1"}).total_cents,3098); // 4
for(const x of [{s1:"11",s2:"1"},{s1:"-1",s2:"0"},{s1:"1e1",s2:"0"},{s1:"",s2:"0"},{s1:"1"},{s1:"1",s2:"1",s3:"1"}])assert.throws(()=>E.estimate(cfg,x)); // 5
let q=E.request(cfg,{s1:"0",s2:"2"},"Note");assert.equal(q.total_cents,1000);assert.equal(q.transmitted,false);assert.equal(q.estimate_only,true);assert.equal(q.lines.length,1); // 6
assert.throws(()=>E.request(cfg,{s1:"0",s2:"0"},""));assert.throws(()=>E.request({...cfg,draft:true},{s1:"1",s2:"0"},"")); // 7
for(const x of [{...cfg,services:[cfg.services[0],cfg.services[0]]},{...cfg,services:[{...cfg.services[0],unit_cents:1.1}]},{...cfg,services:[{...cfg.services[0],max_quantity:1001}]},{...cfg,brand:"EXEMPLE FICTIF"}])assert.throws(()=>E.config(x)); // 8
assert.throws(()=>E.configured({...cfg,draft:true},false));assert.equal(E.configured({...cfg,draft:true},true).draft,false); // 9
const text=E.renderSite('<template id="x">__CONFIG_DATA__</template>',{...cfg,brand:"A </template><script>bad</script>"},true);
assert.equal(text.includes("<script>"),false);assert.equal(text.split("</template>").length,2); // 10
for(let i=0;i<120;i++){let a=i%11,b=i%6;assert.equal(E.estimate(cfg,{s1:String(a),s2:String(b)}).total_cents,1299*a+500*b);} // 11
const free={...cfg,services:[{id:"s1",label:"Gratuit",unit_cents:0,max_quantity:1}]};assert.equal(E.request(free,{s1:"1"},"").total_cents,0); // 12
assert.throws(()=>E.estimate(cfg,{s1:"1",s2:"1"},"x".repeat(201)));assert.throws(()=>E.parseConfig("x".repeat(65537))); // 13
const high={...cfg,services:Array.from({length:30},(_,i)=>({id:"s"+(i+1),label:"X",unit_cents:99999999,max_quantity:1000}))};
assert.equal(E.estimate(high,Object.fromEntries(high.services.map(s=>[s.id,"1000"]))).total_cents,2999999970000); // 14
console.log("PASS 14 independent quote site scenarios");
'''

def page(template,script):
    b64=lambda text:base64.b64encode(hashlib.sha256(text.encode("utf8")).digest()).decode()
    return template.replace("__SCRIPT__","sha256-"+b64(script)).replace("__STYLE__","sha256-"+b64(STYLE)).replace("__CSS__",STYLE).replace("__JS__",script)

def site_template():
    result=page(SITE_HTML,ENGINE+"\n"+SITE_UI)
    if result.count("__CONFIG_DATA__")!=1:raise ValueError("config marker mismatch")
    return result

def embed(config):
    return json.dumps(config,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")

def compile_spec(spec):
    if spec not in ({},CONTRACT):raise ValueError("invalid standalone web contract")
    template=site_template()
    config_script=ENGINE+"\n"+CONFIG_UI.replace("__TEMPLATE_BASE64__",base64.b64encode(template.encode("utf8")).decode())
    return {"index.html":template.replace("__CONFIG_DATA__",embed(SAMPLE)).encode("utf8"),"CONFIGURER.html":page(CONFIG_HTML,config_script).encode("utf8"),
            "GUIDE-FR.txt":README.encode("utf8"),"CONFIG-EXEMPLE.json":json.dumps(SAMPLE,ensure_ascii=False,indent=2).encode("utf8"),
            "START.bat":b'@echo off\r\nstart "" "%~dp0CONFIGURER.html"\r\n'}

def version(members=None):
    if members is None:members=compile_spec(CONTRACT)
    return hashlib.sha256(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in sorted(members.items())},sort_keys=True,separators=(",",":")).encode()).hexdigest()

def task_spec():
    return {"generator":GENERATOR,"generator_version":version(),"functional_contract":CANONICAL,"inputs":INPUTS,"outputs":OUTPUTS,"acceptance_tests":CHECKS}

def review_context():
    return {"operation":"Independent static public estimation site and local buyer configuration editor. Exact declared service quantities/prices; creates deployable index.html, visitors can download an indicative request JSON, never submits a form or receives payment.",
            "inputs":INPUTS,"outputs":OUTPUTS,"workflow":"Buyer configures actual identity/rates locally and hosts generated site; visitor prepares a nonbinding estimate. A draft example is clearly marked and cannot export a request."}

def build(output,sku=SKU):
    if sku!=SKU:raise ValueError("invalid standalone site SKU")
    members=compile_spec(CONTRACT);dest=Path(output)/(sku+".zip")
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(members.items()):
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data)
    return dest

def verify(path,node=None):
    from standalone_format import audit_markup
    members=compile_spec(CONTRACT)
    for name in ("index.html","CONFIGURER.html"):audit_markup(members[name])
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist())!=sorted(members) or any(z.read(k)!=v for k,v in members.items()) or z.testzip():raise ValueError("standalone site archive mismatch")
    node=node or shutil.which("node")
    if not node:raise OSError("Node runtime unavailable")
    run=subprocess.run([node,"-e",NODE_HARNESS],input=ENGINE.encode("utf8"),capture_output=True,timeout=20,check=True)
    if run.stdout.strip()!=b"PASS 14 independent quote site scenarios":raise ValueError("standalone site acceptance failed")
    return {"validator":VALIDATOR,"code_sha256":version(members),"fingerprint":hashlib.sha256(run.stdout.strip()).hexdigest(),"cases":CASES,"valid_cases":CASES}

def verified_identity(db):
    import titan_innovation
    row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(IDENTITY,)).fetchone()
    return bool(row and row[0]==CANONICAL and titan_innovation.capability_verified(db,IDENTITY,CONTRACT))

def private_snapshot(state,now):
    import sqlite3
    from contextlib import closing
    state=Path(state).resolve();db_path=state/"titan-queue.db";path=state/"output"/DIRECTORY/(SKU+".zip")
    try:
        if db_path.resolve()!=db_path or not db_path.is_file():return None
        digest=current_digest(path)
        if digest is None:return None
        with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            if not verified_identity(db):return None
            if not any(json.loads(raw)==task_spec() for (raw,) in db.execute("SELECT spec FROM titan_tasks WHERE state='built' AND artifact_sha256=?",(digest,))):return None
        catalogue=False;public=state/"public-catalog.json"
        if public.is_file() and not public.is_symlink() and public.stat().st_size<=16*1024*1024:
            doc=json.loads(public.read_bytes())
            catalogue=any(r.get("sku")==SKU and r.get("sha256")==digest and r.get("family")=="Web" and r.get("status")=="technical_candidate" and r.get("payment_enabled") is False
                          for r in doc.get("products",[]) if isinstance(r,dict))
        return {"v":1,"kind":"standalone_site","t":int(now),"sku":SKU,"sha256":digest,"compiler_sha256":version(),
                "queue_built":True,"catalogue":catalogue,"technical_state_checks":CASES,"payment_enabled":False}
    except (OSError,ValueError,TypeError,AttributeError,RuntimeError,sqlite3.Error):return None
