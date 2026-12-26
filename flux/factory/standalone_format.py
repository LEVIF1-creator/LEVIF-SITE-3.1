"""One independent interactive FLUX application contract; no Python wrapper."""
import base64,hashlib,json,re,shutil,subprocess,zipfile
from pathlib import Path

KIND="handover_app"
GENERATOR="standalone_app"
DIRECTORY="standalone-apps"
VALIDATOR="handover-app-v1-node-independent-1"
TITLE="Dossier de clôture et passation : liste de contrôle interactive"
DESCRIPTION=("Créer un dossier local et jusqu’à 100 contrôles, définir les justificatifs nécessaires, signaler un blocage et rouvrir une étape. "
    "Reprendre le dossier dans le même navigateur si la sauvegarde locale est disponible, ou exporter/importer un fichier JSON. "
    "Aucune transmission, signature, approbation au nom d’un tiers ou décision de clôture automatique.")
CONTRACT={"kind":KIND}
CANONICAL=json.dumps(CONTRACT,sort_keys=True,separators=(",",":"))
IDENTITY=hashlib.sha256(CANONICAL.encode()).hexdigest()
SKU="FLUX-APP-INNOV-"+IDENTITY.upper()
INPUTS=["project","task","required_evidence","status","evidence","blocking_reason","local_backup"]
OUTPUTS=["validated_progress","blocking_items","ready_for_human_review","portable_json"]
CHECKS=["exact_members","file_local_csp","unique_task_identity","required_evidence","blocking_reason","reopen","progress","valid_import","invalid_import","bounded_data","unsafe_text_rendered_as_text","no_external_requests"]

ENGINE=r'''"use strict";
(() => {
  const keys=(o,ks)=>o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===ks.length&&ks.every(k=>Object.hasOwn(o,k));
  const text=(s,n,empty=false)=>typeof s==="string"&&s.length<=n&&s===s.trim()&&(empty||s.length>0)&&!/[\u0000-\u001f\u007f]/.test(s);
  function validate(s) {
    if(!keys(s,["schema","project","items"])||s.schema!==1||!text(s.project,80)||!Array.isArray(s.items)||s.items.length>100)throw Error("Dossier invalide.");
    const seen=new Set();
    for(const i of s.items){
      if(!keys(i,["id","label","required","status","evidence","issue"])||!Number.isInteger(i.id)||i.id<1||i.id>100||seen.has(i.id)||
        !text(i.label,120)||typeof i.required!=="boolean"||!["pending","blocked","done"].includes(i.status)||!text(i.evidence,200,true)||!text(i.issue,200,true)||
        (i.status==="done"&&i.required&&!i.evidence)||(i.status==="blocked"&&!i.issue)|| (i.status!=="blocked"&&i.issue))
        throw Error("Contrôle invalide : identifiant, statut, justificatif ou motif.");
      seen.add(i.id);
    }
    const raw=JSON.stringify(s);
    if(new TextEncoder().encode(raw).length>65536)throw Error("Dossier limité à 64 Kio.");
    return JSON.parse(raw);
  }
  function fresh(project){return validate({schema:1,project,items:[]});}
  function rename(s,project){const value=validate(s);value.project=project;return validate(value);}
  function add(s,label,required){const value=validate(s);if(value.items.length>=100)throw Error("Maximum 100 contrôles.");
    let id=1;while(value.items.some(i=>i.id===id))id++;
    value.items.push({id,label,required,status:"pending",evidence:"",issue:""});return validate(value);
  }
  function update(s,id,status,evidence,issue){const value=validate(s), i=value.items.find(x=>x.id===id);
    if(!i)throw Error("Contrôle inconnu.");
    i.status=status;i.evidence=evidence;i.issue=issue;return validate(value);
  }
  function summary(s){const value=validate(s),total=value.items.length,done=value.items.filter(i=>i.status==="done").length,blocked=value.items.filter(i=>i.status==="blocked").length;
    return {total,done,blocked,ready:total>0&&done===total};}
  function fromJSON(raw){if(typeof raw!=="string"||new TextEncoder().encode(raw).length>65536)throw Error("Fichier limité à 64 Kio.");return validate(JSON.parse(raw));}
  function toJSON(s){return JSON.stringify(validate(s));}
  globalThis.FluxHandover=Object.freeze({validate,fresh,rename,add,update,summary,fromJSON,toJSON});
})();'''
UI=r'''"use strict";
(() => {
const E=globalThis.FluxHandover,$=id=>document.getElementById(id);
const storeKey="levif-flux-handover-v1";
let state=E.fresh("Nouveau dossier"),corrupt=false,generation=0,persisted=false;
function status(text){$("status").textContent=text;}
function store(){
  try{localStorage.setItem(storeKey,JSON.stringify(state));persisted=true;}catch{persisted=false;}
  $("persistence").textContent=persisted?"Brouillon sauvegardé dans ce navigateur. Exportez régulièrement un fichier JSON.":"Sauvegarde navigateur indisponible : exportez un fichier JSON avant de fermer.";
}
try{
  const raw=localStorage.getItem(storeKey);
  if(raw!==null){try{state=E.fromJSON(raw);persisted=true;}catch{corrupt=true;}}
}catch{}
const labels={pending:"À faire",blocked:"Bloqué",done:"Terminé"};
function render(){
  $("project").value=state.project;
  const summary=E.summary(state);
  $("summary").textContent=summary.done+" / "+summary.total+" terminés ; "+summary.blocked+" bloqués.";
  $("ready").textContent=summary.ready?"Tous les contrôles saisis sont terminés. Validation humaine nécessaire.":"Dossier à compléter ; aucune clôture automatique.";
  $("persistence").textContent=corrupt?"Brouillon illisible : importer une sauvegarde ou démarrer explicitement un nouveau dossier.":persisted?"Brouillon sauvegardé dans ce navigateur. Exportez régulièrement un fichier JSON.":"Sauvegarde navigateur indisponible ou pas encore créée : exportez un JSON.";
  for(const id of ["project","rename","label","required","add","export"])$(id).disabled=corrupt;
  const table=$("items");table.replaceChildren();
  for(const item of state.items){
    const tr=document.createElement("li");tr.className="task";
    const title=document.createElement("strong");title.textContent=item.label+(item.required?" — justificatif requis":"");tr.append(title);
    const ctrl=(label,element)=>{const l=document.createElement("label");l.textContent=label;element.setAttribute("aria-label",label+" : "+item.label);l.append(element);tr.append(l);};
    const select=document.createElement("select");select.id="item-status-"+item.id;
    for(const name of Object.keys(labels)){const op=document.createElement("option");op.value=name;op.textContent=labels[name];select.append(op);}
    select.value=item.status;ctrl("État",select);
    const evidence=document.createElement("input");evidence.id="item-evidence-"+item.id;evidence.maxLength=200;evidence.value=item.evidence;ctrl("Référence du justificatif",evidence);
    const issue=document.createElement("input");issue.id="item-issue-"+item.id;issue.maxLength=200;issue.value=item.issue;ctrl("Motif du blocage",issue);
    const apply=document.createElement("button");apply.id="item-apply-"+item.id;apply.type="button";apply.textContent="Appliquer";apply.setAttribute("aria-label","Appliquer le contrôle : "+item.label);
    apply.addEventListener("click",()=>perform(()=>E.update(state,item.id,select.value,evidence.value.trim(),select.value==="blocked"?issue.value.trim():"")));
    tr.append(apply);table.append(tr);
  }
}
function perform(action){
  if(corrupt){status("Importer une sauvegarde ou créer un nouveau dossier.");return;}
  try{const source=document.activeElement&&document.activeElement.id;let next=action();state=next;generation++;store();render();if(source&&$(source)&&!$(source).disabled)$(source).focus();status("Modifications appliquées.");}catch(e){status(e.message||"Action refusée.");}
}
$("rename").addEventListener("click",()=>perform(()=>E.rename(state,$("project").value.trim())));
$("add").addEventListener("click",()=>{const before=state;perform(()=>E.add(state,$("label").value.trim(),$("required").checked));if(state!==before){$("label").value="";$("required").checked=false;$("label").focus();}});
$("new").addEventListener("click",()=>{if(!confirm("Remplacer le dossier actuel ? Exportez-le avant de le remplacer."))return;
  state=E.fresh("Nouveau dossier");corrupt=false;generation++;store();render();status("Nouveau dossier créé.");});
$("import").addEventListener("change",async()=>{const file=$("import").files[0],ticket=generation;$("import").value="";if(!file)return;status("Lecture de la sauvegarde…");
  if(file.size>65536){status("Fichier trop volumineux.");return;}
  try{const imported=E.fromJSON(new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer()));if(ticket!==generation){status("Dossier modifié pendant la lecture : import annulé.");return;}
    if(!confirm("Remplacer le dossier par la sauvegarde sélectionnée ?"))return;
    if(ticket!==generation)return;
    state=imported;corrupt=false;generation++;store();render();status("Sauvegarde restaurée.");
  }catch{status("Sauvegarde invalide ; dossier actuel conservé.");}});
$("export").addEventListener("click",()=>{try{const data=E.toJSON(state);const out=URL.createObjectURL(new Blob([data],{type:"application/json;charset=utf-8"}));
  const a=document.createElement("a");a.href=out;a.download="flux-passation.json";a.click();setTimeout(()=>URL.revokeObjectURL(out),1000);status("Export JSON demandé.");}catch{status("Export impossible.");}});
render();if(corrupt)status("Sauvegarde locale illisible ; aucune donnée écrasée.");
})();'''
STYLE="""*{box-sizing:border-box}body{margin:0;background:#f4f6fb;color:#15233f;font:16px/1.5 system-ui,sans-serif}
main{max-width:980px;margin:auto;padding:20px}header{margin-bottom:20px}h1{font-size:clamp(1.7rem,5vw,2.4rem);line-height:1.15}section,.task{background:white;border:1px solid #d5deed;border-radius:12px;padding:16px;margin:12px 0}
label{display:block;font-weight:600;margin:8px 0}input:not([type=checkbox]),select,button{font:inherit;min-height:44px;width:100%;margin-top:4px;padding:8px;border:1px solid #607493;border-radius:6px}button{background:#154c94;color:white;font-weight:700;cursor:pointer}button:disabled{background:#e5e9f1;color:#384b68;cursor:default}
button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #b43c15;outline-offset:2px}.row{display:flex;flex-wrap:wrap;gap:8px}.row>*{flex:1 1 200px}ul{padding:0;list-style:none}#summary,#ready,#status{font-weight:600}small{display:block;color:#344a67}#status{min-height:1.5em}
@media(min-width:700px){.task{display:grid;grid-template-columns:1fr 1fr;gap:8px}.task strong,.task button{grid-column:1/-1}}"""
HTML="""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src '__SCRIPT__'; style-src '__STYLE__'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<title>LEVIF FLUX – Passation locale</title><style>__CSS__</style></head>
<body><main><header><p>LEVIF / FLUX · Application locale</p><h1>Clôture et passation</h1><p>Préparer les contrôles et les preuves, sans confondre leur saisie avec une validation humaine.</p></header>
<section aria-label="Dossier"><label for="project">Nom du dossier</label><input id="project" maxlength="80"><button id="rename" type="button">Enregistrer le nom</button>
<p id="summary" aria-live="polite"></p><p id="ready"></p><p id="persistence"></p></section>
<section aria-label="Ajouter un contrôle"><h2>Ajouter un contrôle</h2><label for="label">Contrôle à réaliser</label><input id="label" maxlength="120">
<label><input id="required" type="checkbox"> Un justificatif est requis</label><button id="add" type="button">Ajouter à la liste</button></section>
<section aria-label="Contrôles"><h2>Liste des contrôles</h2><ul id="items"></ul><p id="status" role="status" aria-live="polite"></p></section>
<section aria-label="Sauvegarde portable"><h2>Sauvegarde portable</h2><small>Le fichier JSON contient votre dossier en clair. Conservez-le dans un emplacement privé. Ne renseignez pas de secret ni de données personnelles.</small>
<div class="row"><button id="export" type="button">Exporter le dossier JSON</button><button id="new" type="button">Nouveau dossier</button></div>
<label for="import">Importer une sauvegarde JSON (remplace le dossier après confirmation)</label><input id="import" type="file" accept=".json,application/json"></section>
</main><script>__JS__</script></body></html>"""
README=("LEVIF FLUX — "+TITLE+"\nDécompressez l’archive. Double-cliquez START.bat sous Windows ou ouvrez index.html dans un navigateur moderne compatible localStorage et TextEncoder. "
        "Aucun serveur, compte, dépendance ni connexion extérieure nécessaire. Une sauvegarde de navigateur n’est pas garantie selon le mode privé ou le navigateur ; l’export JSON est la sauvegarde portable. "
        "Importer EXEMPLE.json pour essayer les contrôles fictifs. L’export JSON contient le texte saisi en clair, à conserver en privé. "
        "Ne saisissez ni secrets, mots de passe, données personnelles ni liens sensibles ; renseignez une référence interne de justificatif. "
        "Aucun justificatif n’est envoyé, téléchargé ou vérifié automatiquement. La clôture et l’acceptation effective restent humaines. "
        "Application candidate testée hors ligne ; qualification commerciale et licence commerciale non acquises.\n")
EXAMPLE={"schema":1,"project":"Exemple fictif de livraison","items":[{"id":1,"label":"Documentation remise","required":True,"status":"done","evidence":"DOC-EXEMPLE","issue":""},{"id":2,"label":"Retour de recette","required":True,"status":"blocked","evidence":"","issue":"Attendre une référence de validation"}]}
NODE_HARNESS=r'''const assert=require("node:assert/strict"),vm=require("node:vm");const fs=require("node:fs");
const code=fs.readFileSync(0,"utf8"),ctx=vm.createContext({TextEncoder});vm.runInContext(code,ctx);
const E=ctx.FluxHandover,canon=x=>JSON.stringify(x),expect=(x,y)=>assert.equal(canon(x),canon(y));
let s=E.fresh("Projet");expect(E.summary(s),{total:0,done:0,blocked:0,ready:false}); // 1
s=E.add(s,"Document",true);s=E.add(s,"Contrôle",false);expect(s.items.map(x=>x.id),[1,2]); // 2
assert.throws(()=>E.update(s,1,"done","","")); // 3
assert.throws(()=>E.update(s,1,"blocked","","")); // 4
s=E.update(s,1,"blocked","","attente");expect(E.summary(s),{total:2,done:0,blocked:1,ready:false}); // 5
s=E.update(s,1,"done","REF-1","");s=E.update(s,2,"done","","");expect(E.summary(s),{total:2,done:2,blocked:0,ready:true}); // 6
s=E.update(s,2,"pending","","");expect(E.summary(s),{total:2,done:1,blocked:0,ready:false}); // 7
expect(E.fromJSON(E.toJSON(s)),s); // 8
for(const x of [{...s,extra:1},{...s,schema:2},{...s,items:[s.items[0],s.items[0]]},{...s,items:[{...s.items[0],evidence:""}]}])assert.throws(()=>E.fromJSON(canon(x))); // 9
assert.throws(()=>E.add(s,"x".repeat(121),true));assert.throws(()=>E.fromJSON("x".repeat(65537)));assert.throws(()=>E.update(s,3,"done","","")); // 10
let many=E.fresh("Cap");for(let i=0;i<100;i++)many=E.add(many,"T"+i,false);assert.throws(()=>E.add(many,"overflow",false)); // 11
const original=canon(s);const next=E.rename(s,"<script>alert(1)</script>");assert.equal(next.project,"<script>alert(1)</script>");assert.equal(canon(s),original); // 12
console.log("PASS 12 independent handover state scenarios");
'''

def compile_spec(spec):
    if spec not in ({},CONTRACT):raise ValueError("invalid standalone app contract")
    script=ENGINE+"\n"+UI
    b64=lambda text:base64.b64encode(hashlib.sha256(text.encode("utf8")).digest()).decode()
    page=HTML.replace("__SCRIPT__","sha256-"+b64(script)).replace("__STYLE__","sha256-"+b64(STYLE)).replace("__CSS__",STYLE).replace("__JS__",script)
    return {"index.html":page.encode("utf8"),"GUIDE-FR.txt":README.encode("utf8"),
            "EXEMPLE.json":json.dumps(EXAMPLE,ensure_ascii=False,indent=2).encode("utf8"),
            "START.bat":b'@echo off\r\nstart "" "%~dp0index.html"\r\n'}

def version(members=None):
    if members is None:members=compile_spec(CONTRACT)
    return hashlib.sha256(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in sorted(members.items())},sort_keys=True,separators=(",",":")).encode()).hexdigest()

def task_spec():
    return {"generator":GENERATOR,"generator_version":version(),"functional_contract":CANONICAL,"inputs":INPUTS,"outputs":OUTPUTS,"acceptance_tests":CHECKS}

def review_context():
    return {"operation":"Interactive local handover checklist: create/rename one plan, add up to 100 unique controls, record required evidence references and blocking reasons, reopen controls, report progress for human review, validate and export/import JSON. No legal approval, no network.",
            "inputs":INPUTS,"outputs":OUTPUTS,"workflow":"Local browser application with editable state, not a CSV calculation or a site skin."}

def build(output,sku=SKU):
    if sku!=SKU:raise ValueError("invalid standalone SKU")
    members=compile_spec(CONTRACT);dest=Path(output)/(sku+".zip")
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(members.items()):
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data)
    return dest

def audit_markup(page):
    from html.parser import HTMLParser
    class Controls(HTMLParser):
        def __init__(self):
            super().__init__();self.ids=set();self.inputs=set();self.labels=set();self.label_depth=0;self.lang=None;self.status=False
        def handle_starttag(self,tag,attrs):
            data=dict(attrs)
            if tag=="html":self.lang=data.get("lang")
            if tag=="label":
                self.label_depth+=1
                if data.get("for"):self.labels.add(data["for"])
            if "id" in data:
                if data["id"] in self.ids:raise ValueError("duplicate HTML id")
                self.ids.add(data["id"])
            if tag in ("input","select","textarea"):
                ident=data.get("id")
                if not ident:raise ValueError("unnamed form control")
                self.inputs.add(ident)
                if self.label_depth:self.labels.add(ident)
            if tag=="button" and data.get("type")!="button":raise ValueError("unexpected submitting control")
            if data.get("id")=="status" and data.get("role")=="status" and data.get("aria-live")=="polite":self.status=True
            if tag in ("script","link","img") and data.get("src",data.get("href")):
                raise ValueError("unexpected remote resource")
        def handle_endtag(self,tag):
            if tag=="label":self.label_depth-=1
    parser=Controls();parser.feed(page.decode("utf8"))
    if parser.lang!="fr" or not parser.status or not parser.inputs<=parser.labels:
        raise ValueError("missing language, status or static control label")
    if b"connect-src 'none'" not in page or b"form-action 'none'" not in page or b"min-height:44px" not in page:
        raise ValueError("missing local-only/target size guard")
    return True

def verify(path,node=None):
    members=compile_spec(CONTRACT)
    audit_markup(members["index.html"])
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist())!=sorted(members) or any(z.read(k)!=v for k,v in members.items()) or z.testzip():
            raise ValueError("standalone app archive mismatch")
    node=node or shutil.which("node")
    if not node:raise OSError("Node runtime unavailable")
    run=subprocess.run([node,"-e",NODE_HARNESS],input=ENGINE.encode("utf8"),capture_output=True,timeout=20,check=True)
    if run.stdout.strip()!=b"PASS 12 independent handover state scenarios":raise ValueError("standalone app acceptance failed")
    return {"validator":VALIDATOR,"code_sha256":version(members),"fingerprint":hashlib.sha256(run.stdout.strip()).hexdigest(),"cases":12,"valid_cases":12}

def approved_contracts(db):
    import titan_innovation
    titan_innovation.init(db)
    row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(IDENTITY,)).fetchone()
    if not row or row[0]!=CANONICAL or not titan_innovation.capability_verified(db,IDENTITY,CONTRACT):return {}
    return {version():SKU}

def verified_identity(db):
    """Check without committing: safe for a read-only archive verifier."""
    import titan_innovation
    row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(IDENTITY,)).fetchone()
    return bool(row and row[0]==CANONICAL and titan_innovation.capability_verified(db,IDENTITY,CONTRACT))

def current_digest(path):
    """Bounded immutable read; restore or count only an exact archive identity."""
    from factory import archive_identity
    path=Path(path).absolute()
    if path.resolve()!=path or not path.is_file() or not 0<path.stat().st_size<=2*1024*1024:return None
    before=archive_identity(path)
    with path.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    return digest if archive_identity(path)==before else None

def private_snapshot(state,now):
    """Report only immutable artifact identity and bounded public-candidate gates."""
    import sqlite3
    from contextlib import closing
    state=Path(state).resolve()
    db_path=state/"titan-queue.db";path=state/"output"/DIRECTORY/(SKU+".zip")
    try:
        if db_path.resolve()!=db_path or not db_path.is_file():return None
        digest=current_digest(path)
        if digest is None:return None
        with closing(sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            if not verified_identity(db):return None
            if not any(json.loads(raw)==task_spec() for (raw,) in db.execute("SELECT spec FROM titan_tasks WHERE state='built' AND artifact_sha256=?",(digest,))):return None
        catalogue=False
        public=state/"public-catalog.json"
        if public.is_file() and not public.is_symlink() and public.stat().st_size<=16*1024*1024:
            doc=json.loads(public.read_bytes())
            catalogue=any(r.get("sku")==SKU and r.get("sha256")==digest and r.get("family")=="Application" and r.get("status")=="technical_candidate" and r.get("payment_enabled") is False
                          for r in doc.get("products",[]) if isinstance(r,dict))
        return {"v":1,"kind":"standalone_app","t":int(now),"sku":SKU,"sha256":digest,"compiler_sha256":version(),
                "queue_built":True,"catalogue":catalogue,"technical_state_checks":12,"payment_enabled":False}
    except (OSError,ValueError,TypeError,AttributeError,RuntimeError,sqlite3.Error):return None
