"""Build and qualify the existing web generator in an isolated workspace."""
import argparse, json, shutil, subprocess, sys, tempfile, zipfile, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def build(output):
    source=ROOT/"flux/web-library/v3.3"
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        work=Path(d)/"web"
        shutil.copytree(source,work)
        pages=list((work/"demos").glob("*/*/index.html"))
        if len(pages)!=90: raise ValueError(f"Expected 90 existing demos, got {len(pages)}")
        for page in pages:
            if "module-result" not in page.read_text(encoding="utf8"): raise ValueError(str(page))
        reports=[]
        for page in sorted((work/"demos").glob("*/*/index.html")):
            sku="WEB-V33-"+page.parent.parent.name+"-"+page.parent.name
            dest=output/(sku+".zip")
            temp=output/(sku+".tmp")
            with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as z:
                for p in sorted(page.parent.rglob("*")):
                    if p.is_file():z.write(p,p.relative_to(page.parent))
                z.writestr("README.txt","LEVIF FLUX — demonstration web. Ouvrir index.html. Qualification commerciale non acquise.")
            with zipfile.ZipFile(temp) as z:
                if z.testzip():raise ValueError(sku)
            temp.replace(dest)
            reports.append({"sku":sku,"sha256":hashlib.sha256(dest.read_bytes()).hexdigest(),"status":"existing_demo_packaged_browser_retest_pending"})
        (output/"web-report.json").write_text(json.dumps(reports,indent=2),encoding="utf8")
        return len(reports)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);print(build(p.parse_args().output))


STATIC_ENGINE="\"use strict\";\n// A closed grammar of local operations; no eval, network access or model code.\nconst LIMIT=262144;\nfunction parseCSV(input){\n  if(typeof input!==\"string\"||input.length>LIMIT)throw Error(\"CSV limité à 256 Kio\");\n  input=input.replace(/^\\uFEFF/,\"\");\n  const rows=[];let row=[],cell=\"\",quoted=false,closed=false,started=false;\n  function field(){row.push(cell);cell=\"\";closed=false;started=false;}\n  function record(){field();if(row.length>1||row[0]!==\"\")rows.push(row);row=[];if(rows.length>2001)throw Error(\"Limite de 2 000 lignes\");}\n  for(let i=0;i<input.length;i++){\n    const c=input[i];\n    if(quoted){if(c==='\"'){if(input[i+1]==='\"'){cell+='\"';i++;}else{quoted=false;closed=true;}}else cell+=c;continue;}\n    if(c===\",\"){field();continue;}\n    if(c===\"\\r\"||c===\"\\n\"){if(c===\"\\r\"&&input[i+1]===\"\\n\")i++;record();continue;}\n    if(closed)throw Error(\"CSV invalide après guillemet\");\n    if(c==='\"'){if(started)throw Error(\"Guillemet inattendu\");quoted=true;started=true;continue;}\n    started=true;cell+=c;\n  }\n  if(quoted)throw Error(\"Guillemet non fermé\");\n  if(row.length||cell!==\"\"||started||closed)record();\n  return rows;\n}\nfunction csv(rows){return rows.map(r=>r.map(v=>{let s=String(v);return /[\",\\r\\n]/.test(s)?'\"'+s.replace(/\"/g,'\"\"')+'\"':s;}).join(\",\")).join(\"\\r\\n\")+\"\\r\\n\";}\nfunction number(v){let s=v.trim();if(!/^\\+?[0-9]{1,30}$/.test(s))throw Error(\"Entier positif ou nul attendu (30 chiffres maximum)\");return BigInt(s);}\nfunction date(v){if(!/^\\d{4}-\\d{2}-\\d{2}$/.test(v)||v.startsWith(\"0000\"))throw Error(\"Date ISO AAAA-MM-JJ attendue\");const d=new Date(v+\"T00:00:00Z\");if(!Number.isFinite(d.getTime())||d.toISOString().slice(0,10)!==v)throw Error(\"Date invalide\");return v;}\nfunction run(contract,header,columns,input){\n  const rows=parseCSV(input);\n  if(!rows.length||JSON.stringify(rows[0])!==JSON.stringify(header))throw Error(\"Colonnes CSV incorrectes\");\n  const data=rows.slice(1).map(row=>{if(row.length!==header.length)throw Error(\"Ligne CSV incomplète\");return Object.fromEntries(header.map((k,i)=>[k,row[i]]));});\n  let result=[];\n  if(contract.kind===\"rule\"){\n    const ops={gt:(a,b)=>a>b,lt:(a,b)=>a<b,ge:(a,b)=>a>=b,le:(a,b)=>a<=b,eq:(a,b)=>a===b};\n    const op=ops[contract.operator];if(!op)throw Error(\"Opérateur inconnu\");\n    for(const r of data){const a=number(r[contract.actual]),b=number(r[contract.threshold]);if(op(a,b))result.push([r[contract.identifier],a,b]);}\n  }else if(contract.kind===\"audit\"){\n    const seen=new Set();\n    for(const r of data){\n      const id=r.record_id.trim();if(!id)throw Error(\"Identifiant manquant\");\n      for(const check of contract.checks){\n        let issue=false;\n        if(check===\"required\")issue=!r.required_value.trim();\n        else if(check===\"numeric_range\"){let n=number(r.value),a=number(r.minimum),b=number(r.maximum);if(a>b)throw Error(\"Intervalle inversé\");issue=n<a||n>b;}\n        else if(check===\"date_order\")issue=date(r.end_date)<date(r.start_date);\n        else if(check===\"reference_match\"){let a=r.source_reference.trim(),b=r.target_reference.trim();issue=!a||!b||a!==b;}\n        else if(check===\"unique\")issue=seen.has(id);\n        else throw Error(\"Contrôle inconnu\");\n        if(issue)result.push([id,check]);\n      }seen.add(id);\n    }\n  }else if(contract.kind===\"pipeline\"){\n    const stages=new Set(contract.stages),seen=new Map(),groups=new Map();\n    for(const r of data){\n      const id=r.record_id.trim(),g=r.group_id.trim(),v=number(r.value),lim=number(r.limit);\n      if(!id||!g)throw Error(\"Identifiant manquant\");\n      if(stages.has(\"unique\")){\n        const signature=JSON.stringify([g,String(v),String(lim)]);\n        if(seen.has(id)){if(seen.get(id)!==signature)throw Error(\"Doublon contradictoire\");continue;}\n        seen.set(id,signature);\n      }\n      const prev=groups.get(g)||[0n,0,v,v,lim];\n      if(prev[4]!==lim)throw Error(\"Limite incohérente\");\n      groups.set(g,[prev[0]+v,prev[1]+1,v<prev[2]?v:prev[2],v>prev[3]?v:prev[3],lim]);\n    }\n    const overall=[...groups.values()].reduce((a,r)=>a+r[0],0n);\n    for(const [g,[total,count,low,high,lim]] of groups){\n      if(stages.has(\"alert\")&&total<=lim)continue;\n      const r=[g,total,count,low,high,lim];\n      if(stages.has(\"share\"))r.push(overall?total*10000n/overall:0n);\n      if(stages.has(\"alert\"))r.push(total-lim);\n      result.push(r);\n    }\n    const cmp=(a,b)=>{const x=Array.from(a[0]),y=Array.from(b[0]);for(let i=0;i<Math.min(x.length,y.length);i++){const d=x[i].codePointAt(0)-y[i].codePointAt(0);if(d)return d;}return x.length-y.length;};\n    result.sort((a,b)=>stages.has(\"rank\")&&a[1]!==b[1]?(a[1]>b[1]?-1:1):cmp(a,b));\n    if(stages.has(\"rank\"))result.forEach((r,i)=>r.push(i+1));\n  }else throw Error(\"Contrat inconnu\");\n  return csv([columns,...result]);\n}\nconst api={run,parseCSV,csv};\nif(typeof module!==\"undefined\"&&module.exports)module.exports=api;\nelse globalThis.FluxEngine=api;\n"
STATIC_UI="\"use strict\";\nconst $=id=>document.getElementById(id);\nlet result=\"\";\nfunction reset(){result=\"\";$(\"output\").value=\"\";$(\"save\").disabled=true;}\nfunction status(text){$(\"status\").textContent=text;}\n$(\"sample\").onclick=()=>{reset();$(\"input\").value=FluxConfig.example;status(\"Exemple chargé.\");};\n$(\"input\").oninput=reset;\n$(\"file\").onchange=async()=>{reset();const f=$(\"file\").files[0];if(!f)return;if(f.size>262144){status(\"Fichier trop volumineux.\");return;}try{$(\"input\").value=await f.text();status(\"Fichier chargé.\");}catch{status(\"Lecture impossible.\");}};\n$(\"run\").onclick=()=>{reset();try{result=FluxEngine.run(FluxConfig.contract,FluxConfig.header,FluxConfig.columns,$(\"input\").value);$(\"output\").value=result;$(\"save\").disabled=false;status(\"Traitement terminé. Vérifiez le résultat.\");}catch(e){status(e.message);}};\n$(\"save\").onclick=()=>{if(!result)return;const url=URL.createObjectURL(new Blob([result],{type:\"text/csv;charset=utf-8\"}));const a=document.createElement(\"a\");a.href=url;a.download=\"flux-resultat.csv\";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};\n"
STATIC_PAGE="<!doctype html><html lang=\"fr\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'none'; img-src 'self'; base-uri 'none'; form-action 'none'\"><meta name=\"referrer\" content=\"no-referrer\"><title>__TITLE__ | FLUX</title><link rel=\"stylesheet\" href=\"style.css\"></head><body><header><nav><strong>LEVIF / FLUX</strong><a href=\"#outil\">Outil métier</a><a href=\"#usage\">Mode d'emploi</a></nav></header><main><section class=\"hero\"><p class=\"eyebrow\">SITE SPÉCIALISÉ • ÉDITION STATIQUE</p><h1>__TITLE__</h1><p>__DESCRIPTION__</p><a class=\"cta\" href=\"#outil\">Utiliser l'outil</a></section><section id=\"usage\"><h2>Mode d'emploi</h2><p>Préparez vos données au format CSV. Colonnes : <code>__INPUT__</code>. Chargez l'exemple fourni avant d'utiliser vos propres données. Les traitements se font exclusivement dans votre navigateur.</p></section><section id=\"outil\"><h2>Atelier interactif</h2><label for=\"file\">Importer un CSV (256 Kio maximum)</label><input id=\"file\" type=\"file\" accept=\".csv,text/csv\"><p><button id=\"sample\">Charger un exemple</button></p><label for=\"input\">Données CSV</label><textarea id=\"input\" spellcheck=\"false\"></textarea><button class=\"primary\" id=\"run\">Analyser</button><p id=\"status\" role=\"status\" aria-live=\"polite\"></p><label for=\"output\">Résultat : __OUTPUT__</label><textarea id=\"output\" readonly></textarea><button id=\"save\" disabled>Exporter le CSV</button></section><section><h2>Confidentialité et limites</h2><p>Pas de compte, de serveur de traitement, de traceur ou de transfert de vos données. Vérifiez les résultats avant toute décision métier. Les fichiers exportés sont des données CSV brutes : importez les identifiants en texte dans un tableur.</p></section></main><footer>LEVIF FLUX — modèle personnalisable, recette navigateur et validation commerciale requises.</footer><script src=\"config.js\"></script><script src=\"engine.js\"></script><script src=\"interface.js\"></script></body></html>"
STATIC_STYLE=":root{color-scheme:light}*{box-sizing:border-box}body{margin:0;background:#f4f4ef;color:#212824;font:16px/1.6 system-ui,sans-serif}header,footer{padding:18px 5%;border-bottom:1px solid #c9cfc5}nav{display:flex;flex-wrap:wrap;gap:20px;align-items:center}nav strong{margin-right:auto}a{color:#243d31}main{max-width:980px;margin:auto;padding:20px}section{margin:20px 0;padding:24px;background:white;border:1px solid #c9cfc5}.hero{padding:clamp(24px,7vw,72px);background:#e3e9dc}.eyebrow{font-size:12px;letter-spacing:.13em}h1{font-size:clamp(30px,5vw,56px);line-height:1.08;overflow-wrap:anywhere}h2{font-size:25px}label{display:block;font-weight:600;margin:12px 0}textarea{width:100%;min-height:145px;font:14px monospace;padding:12px;border:1px solid #7d8c82}button,.cta{display:inline-block;padding:11px 16px;border:1px solid #243d31;background:white;color:#243d31;cursor:pointer;text-decoration:none}.primary,.cta{background:#243d31;color:white}button:disabled{opacity:.55}code{overflow-wrap:anywhere}footer{font-size:13px}#status{min-height:1.5em}button:focus-visible,a:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid #a47721;outline-offset:3px}"
STATIC_VERIFY="const fs=require(\"node:fs\"),path=require(\"node:path\"),assert=require(\"node:assert/strict\");const dir=process.argv[2];const engine=require(path.join(dir,\"engine.js\"));const x=JSON.parse(fs.readFileSync(path.join(dir,\"fixture.json\"),\"utf8\"));const run=s=>engine.parseCSV(engine.run(x.contract,x.header,x.columns,s));assert.deepEqual(run(x.example),[x.columns,...x.expected]);assert.deepEqual(run(\"\\uFEFF\"+x.example),[x.columns,...x.expected]);assert.deepEqual(run(x.header.join(\",\")+\"\\n\"),[x.columns]);assert.throws(()=>run(\"wrong\\n1\\n\"));assert.throws(()=>run(x.header.join(\",\")+\"\\n\\\"unterminated\"));assert.deepEqual(engine.parseCSV('a,b\\r\\n\"hello, world\",\"quote\"\"here\"\\r\\n'),[[\"a\",\"b\"],[\"hello, world\",'quote\"here']]);assert.throws(()=>engine.parseCSV(\"a\".repeat(262145)));console.log(\"7 offline engine checks passed\");"

STATIC_UI_SAFE='"use strict";\nconst $=id=>document.getElementById(id);\nlet generation=0,result="",resultInput=null,loading=false;\nfunction controls(){$("run").disabled=loading||!$("input").value.trim();$("save").disabled=!result||resultInput!==$("input").value;$("run").setAttribute("aria-busy",String(loading));}\nfunction reset(){generation++;loading=false;result="";resultInput=null;$("output").value="";controls();return generation;}\nfunction status(text){$("status").textContent=text;}\n$("sample").onclick=()=>{reset();$("file").value="";$("input").value=FluxConfig.example;controls();status("Exemple chargé.");};\n$("input").oninput=()=>{reset();$("file").value="";status("Données modifiées : recalcul nécessaire.");};\n$("file").onchange=async()=>{const job=reset();const f=$("file").files[0];$("input").value="";loading=true;controls();try{if(!f){status("Aucun fichier sélectionné.");return;}if(f.size>262144){status("Fichier trop volumineux.");return;}status("Lecture du fichier…");const text=await f.text();if(job!==generation)return;$("input").value=text;status("Fichier chargé.");}catch{if(job===generation)status("Lecture impossible.");}finally{if(job===generation){loading=false;controls();}}};\n$("run").onclick=()=>{if(loading||!$("input").value.trim())return;reset();try{const input=$("input").value;result=FluxEngine.run(FluxConfig.contract,FluxConfig.header,FluxConfig.columns,input);resultInput=input;$("output").value=result;controls();status("Traitement terminé. Vérifiez le résultat.");}catch(e){status(e.message);}};\n$("save").onclick=()=>{if(!result||resultInput!==$("input").value){reset();status("Données modifiées : recalcul nécessaire.");return;}const url=URL.createObjectURL(new Blob([result],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="flux-resultat.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};\ncontrols();\n'
STATIC_SAFETY_HARNESS='const fs=require(\'node:fs\'),vm=require(\'node:vm\'),assert=require(\'node:assert/strict\');\nconst parts=JSON.parse(fs.readFileSync(0,\'utf8\'));const elements={};for(const id of [\'status\',\'file\',\'sample\',\'input\',\'output\',\'run\',\'save\'])elements[id]={value:\'\',files:[],disabled:false,textContent:\'\',attrs:{},setAttribute(k,v){this.attrs[k]=v;}};\nlet downloads=0;const spec={kind:\'rule\',identifier:\'id\',actual:\'value\',threshold:\'limit\',operator:\'gt\'};const ctx={TextEncoder,AbortController,document:{getElementById:id=>elements[id],createElement:()=>({click(){downloads++;}})},FluxConfig:{contract:spec,header:[\'id\',\'value\',\'limit\'],columns:[\'id\',\'observed\',\'threshold\'],example:\'id,value,limit\\nA,2,1\\n\'},Blob,URL:{createObjectURL:()=>"blob:fixture",revokeObjectURL:()=>{}},setTimeout:()=>{}};\nvm.createContext(ctx);vm.runInContext(parts.engine,ctx);vm.runInContext(parts.ui,ctx);const e=elements,input=v=>{e.input.value=v;e.input.oninput();};\nconst run=s=>ctx.FluxEngine.run(spec,ctx.FluxConfig.header,ctx.FluxConfig.columns,s);\n(async()=>{\nassert(e.run.disabled);e.sample.onclick();e.run.onclick();assert.equal(e.output.value,\'id,observed,threshold\\r\\nA,2,1\\r\\n\');assert(!e.save.disabled);e.save.onclick();assert.equal(downloads,1);\nfor(const id of [\'=1+1\',\'+1\',\'-1\',\'@A\',\'＝1\',\'"X;=1"\',\'"X\\nA"\',\'\'])assert.throws(()=>run(\'id,value,limit\\n\'+id+\',2,1\\n\'));\nassert.throws(()=>ctx.FluxEngine.parseCSV(\'é\'.repeat(150000)));assert.equal(ctx.FluxEngine.parseCSV(\'é\'.repeat(131072))[0][0].length,131072);\n// Exact large integers and standard legitimate input are preserved.\nassert.equal(run(\'id,value,limit\\nA,999999999999999999999999999999,999999999999999999999999999998\\n\'),\'id,observed,threshold\\r\\nA,999999999999999999999999999999,999999999999999999999999999998\\r\\n\');\nlet finish;e.file.files=[{size:10,text:()=>new Promise(r=>finish=r)}];const read=e.file.onchange();assert(e.run.disabled);input(\'id,value,limit\\nB,3,1\\n\');finish(\'OLD_FILE\');await read;assert(e.input.value.includes(\'B,3,1\'));e.run.onclick();assert(e.output.value.includes(\'B,3,1\'));\ne.file.files=[{size:262145,text:async()=>{throw Error(\'must not read\')}}];await e.file.onchange();assert.equal(e.input.value,\'\');assert(e.run.disabled);assert(e.save.disabled);\ne.sample.onclick();e.run.onclick();e.input.value=\'changed\';e.save.onclick();assert.equal(downloads,1);assert(e.save.disabled);\nconsole.log(\'PASS 7 offline site safety scenarios\');})().catch(err=>{console.error(err);process.exitCode=1;});\n'

def safe_site_engine():
    pairs=(
        ('input.length>LIMIT','input.length>LIMIT||new TextEncoder().encode(input).length>LIMIT'),
        ('function run(contract,header,columns,input){','function identifier(v){\n  const trimmed=v.trim();const normalized=trimmed.normalize("NFKC");\n  if(!trimmed||trimmed.length>200||/^[=+@-]/.test(normalized)||/[;",]/.test(normalized)||/[\\x00-\\x1f\\x7f]/.test(v))throw Error("Identifiant vide ou non sûr pour CSV");\n  return v;\n}\nfunction run(contract,header,columns,input){'),
        ('if(op(a,b))result.push([r[contract.identifier],a,b]);','const id=identifier(r[contract.identifier]);if(op(a,b))result.push([id,a,b]);'),
        ('const id=r.record_id.trim();if(!id)throw Error("Identifiant manquant");','const id=identifier(r.record_id).trim();'),
        ('const id=r.record_id.trim(),g=r.group_id.trim(),v=number(r.value),lim=number(r.limit);','const id=identifier(r.record_id).trim(),g=identifier(r.group_id).trim(),v=number(r.value),lim=number(r.limit);'),
    )
    code=STATIC_ENGINE
    for old,new in pairs:
        if code.count(old)!=1:raise ValueError('static engine template mismatch')
        code=code.replace(old,new,1)
    return code

def safe_site_members(base,contract,original):
    members=dict(original)
    if members.get('engine.js')!=STATIC_ENGINE.encode('utf8') or members.get('interface.js')!=STATIC_UI.encode('utf8'):raise ValueError('unrecognized source site')
    members['engine.js']=safe_site_engine().encode('utf8');members['interface.js']=STATIC_UI_SAFE.encode('utf8')
    members['style.css']+=b'button,.cta{min-height:44px}input[type=file]{max-width:100%}textarea{font-size:16px}button:disabled{opacity:1;color:#666;background:#eee}@media(max-width:480px){main{padding:10px}section{padding:12px}}'
    members['README.txt']+=('\nProtection : 256 Kio UTF-8 réels, identifiants non vides et sans préfixes de formule, séparateurs ou caractères de contrôle ; conserver les identifiants originaux en réserve si le CSV est refusé. Un résultat n’est exportable que pour les données affichées. Aucun accès réseau.\n').encode('utf8')
    return members

def verify_site_safety(members,node):
    if members.get('engine.js')!=safe_site_engine().encode('utf8') or members.get('interface.js')!=STATIC_UI_SAFE.encode('utf8'):raise ValueError('unexpected static UI source')
    data=json.dumps({'engine':members['engine.js'].decode('utf8'),'ui':members['interface.js'].decode('utf8')})
    result=subprocess.run([node,'-e',STATIC_SAFETY_HARNESS],input=data.encode(),capture_output=True,timeout=20,check=True)
    if result.stdout.strip()!=b'PASS 7 offline site safety scenarios':raise ValueError('site safety acceptance failed')
    return 7

def approved_sites(db):
    import titan_innovation,build_utilities
    titan_innovation.init(db)
    candidates={sku:dict(contract,kind="rule") for sku,contract in build_utilities.RULE_CONTRACTS.items()}
    for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved'"):
        spec=json.loads(raw)
        if spec.get("kind") in ("rule","audit","pipeline"):candidates["FLUX-PY-INNOV-"+key.upper()]=spec
    return candidates

def site_members(base,contract):
    import html,titan_innovation
    from titan_intelligence import AUDIT_LABELS,PIPELINE_LABELS
    kind=contract["kind"]
    if kind not in ("rule","audit","pipeline"):raise ValueError("unsupported static operation")
    spec=titan_innovation.COMPILERS[kind](contract)
    header,columns,fixture,expected,_=spec
    if kind=="rule":
        title="Contrôle de seuil — "+contract["actual"].replace("_"," ")
        description="Comparer une mesure à une limite et isoler les enregistrements correspondant à la condition métier."
    elif kind=="audit":
        title="Audit de données — "+", ".join(AUDIT_LABELS[c] for c in contract["checks"])
        description="Contrôler plusieurs critères indépendants et obtenir un registre des anomalies."
    else:
        title="Analyse groupée — "+", ".join(PIPELINE_LABELS[c] for c in contract["stages"])
        description="Analyser des données groupées avec les opérations sélectionnées dans ce contrat."
    data={"contract":contract,"header":header.split(","),"columns":columns.split(","),"example":header+"\n"+fixture,"expected":expected}
    config={k:v for k,v in data.items() if k!="expected"}
    page=STATIC_PAGE
    for key,value in {"TITLE":title,"DESCRIPTION":description,"INPUT":header,"OUTPUT":columns}.items():page=page.replace("__"+key+"__",html.escape(value))
    files={"index.html":page,"style.css":STATIC_STYLE,"engine.js":STATIC_ENGINE,"interface.js":STATIC_UI,
           "config.js":"const FluxConfig = "+json.dumps(config,ensure_ascii=True,separators=(",",":"))+";\n",
           "fixture.json":json.dumps(data,ensure_ascii=False,indent=2),"example.csv":data["example"],
           "README.txt":"LEVIF FLUX — site statique spécialisé, édition de "+base+"\nPublier uniquement les fichiers du site après recette navigateur, ou utiliser un serveur HTTP local. Aucun backend nécessaire. Personnaliser le texte et l'identité visuelle avant usage. CSV UTF-8, entiers positifs ou nuls de 30 chiffres maximum, dates ISO AAAA-MM-JJ. Limites 256 Kio et 2 000 lignes. Tests Node hors ligne; pas de recette graphique ni de qualification commerciale acquise. Aucune publication automatique."}
    return {k:v.encode("utf8") for k,v in files.items()}

def verify_site(path,base,contract,node=None):
    """Run only exact trusted generated JS against an independently supplied fixture."""
    expected=site_members(base,contract)
    with zipfile.ZipFile(path) as z:
        def matches(members):return sorted(z.namelist())==sorted(members) and all(z.read(n)==data for n,data in members.items())
        if not matches(expected):
            expected=safe_site_members(base,contract,expected)
            if not matches(expected):raise ValueError("unrecognized static edition")
    node=node or shutil.which("node")
    if not node:raise OSError("Node runtime unavailable")
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        for n,data in expected.items():(folder/n).write_bytes(data)
        test=folder/"verify.cjs"
        test.write_text(STATIC_VERIFY,encoding="utf8")
        subprocess.run([node,str(test),str(folder)],cwd=folder,check=True,timeout=25,capture_output=True)
        for name in ("config.js","interface.js"):
            subprocess.run([node,"--check",str(folder/name)],cwd=folder,check=True,timeout=15,capture_output=True)
    return ["exact_archive","expected_output_js","utf8_bom","empty_input","invalid_header","malformed_csv","quoted_csv","bounded_input","interface_syntax"]

def prepare_site_ui_revision(raw,base,contract,digest,inspect,privacy_gate,node):
    import io
    if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('old site digest mismatch')
    original=site_members(base,contract);safe=safe_site_members(base,contract,original)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        privacy_gate(z)
        if sorted(z.namelist())==sorted(safe) and all(z.read(k)==v for k,v in safe.items()):return None
        if sorted(z.namelist())!=sorted(original) or any(z.read(k)!=v for k,v in original.items()) or z.testzip():raise ValueError('unrecognized source site')
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in sorted(safe.items()):
            info=zipfile.ZipInfo(k,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,v)
    data=stream.getvalue()
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'candidate.zip';path.write_bytes(data);inspect(path)
        with zipfile.ZipFile(path) as z:privacy_gate(z)
        checks=verify_site(path,base,contract,node)
    return data,len(checks),verify_site_safety(safe,node)

def produce_sites(db,state,inspect,privacy_gate,limit=5,*,revision_only=False):
    import os,time,re,build_utilities,titan_queue,titan_innovation
    state=Path(state)
    node=shutil.which("node")
    if not node:return {"status":"awaiting_node_runtime","new":0,"verified_editions":None}
    out=state/"output"/"static-sites"
    out.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(state).free<2*1024**3:return {"status":"low_disk","new":0}
    titan_queue.init(db)
    db.execute("""CREATE TABLE IF NOT EXISTS static_site_editions(
        sku TEXT PRIMARY KEY,digest TEXT,attempts INTEGER NOT NULL DEFAULT 0,
        retry_after REAL NOT NULL DEFAULT 0,error TEXT)""")
    db.commit()
    built={r[0] for r in db.execute("SELECT artifact_sha256 FROM titan_tasks WHERE state='built'")}
    results=[];revision_attempted=False
    for base,contract in sorted(approved_sites(db).items()):
        if len(results)>=max(1,min(10,limit)):break
        if not re.fullmatch(r"FLUX-PY-[A-Z0-9-]{1,140}",base):continue
        sku=base+"-SITE-V1";dest=out/(sku+".zip")
        old=db.execute("SELECT digest,attempts,retry_after FROM static_site_editions WHERE sku=?",(sku,)).fetchone()
        if old and old[0] and dest.is_file() and not dest.is_symlink() and hashlib.sha256(dest.read_bytes()).hexdigest()==old[0]:
            if not revision_attempted and (revision_only or (os.name=='nt' and os.environ.get('GITHUB_ACTIONS')!='true')):
                import build_apps
                revision_attempted=build_apps.upgrade_ui_artifact(db,state,dest,old[0],lambda raw:prepare_site_ui_revision(raw,base,contract,old[0],inspect,privacy_gate,node))
            continue
        if revision_only:continue  # Never manufacture a missing edition in the revision pass.
        if old and (old[1]>=5 or old[2]>time.time()):continue
        source=state/"output"/"utilities"/(base+".zip")
        if not source.is_file() or source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() not in built:continue
        attempts=(old[1] if old else 0)+1
        try:
            inspect(source)
            h,c,f,e,b=titan_innovation.COMPILERS[contract["kind"]](contract)
            with zipfile.ZipFile(source) as z:
                privacy_gate(z)
                if z.read("app.py")!=build_utilities.source(h,c,b).encode("utf8") or z.read("example.csv")!=(h+"\n"+f).encode("utf8"):raise ValueError("base archive mismatch")
            with tempfile.TemporaryDirectory(dir=out) as d:
                staged=Path(d)/dest.name
                members=safe_site_members(base,contract,site_members(base,contract));verify_site_safety(members,node)
                with zipfile.ZipFile(staged,"w",zipfile.ZIP_DEFLATED) as z:
                    for n,data in members.items():z.writestr(n,data)
                inspect(staged)
                with zipfile.ZipFile(staged) as z:privacy_gate(z)
                verify_site(staged,base,contract,node)
                if dest.is_symlink():raise ValueError("unsafe destination")
                if not dest.exists():
                    try:os.link(staged,dest)
                    except FileExistsError:pass
                if dest.is_symlink():raise ValueError("unsafe destination")
                verify_site(dest,base,contract,node)
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
            with db:db.execute("INSERT OR REPLACE INTO static_site_editions VALUES(?,?,0,0,NULL)",(sku,digest))
            results.append({"sku":sku,"status":"offline_verified_browser_review_required","new":not bool(old and old[0])})
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,KeyError,subprocess.SubprocessError) as e:
            with db:db.execute("INSERT OR REPLACE INTO static_site_editions VALUES(?,NULL,?,?,?)",(sku,attempts,time.time()+min(3600,60*2**attempts),type(e).__name__))
            results.append({"sku":sku,"status":"deferred","error":type(e).__name__})
    verified=0
    for sku,digest in db.execute("SELECT sku,digest FROM static_site_editions WHERE digest IS NOT NULL"):
        path=out/(sku+".zip")
        if path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:verified+=1
    return {"status":"completed","new":sum(x.get("new",False) for x in results),"verified_editions":verified,"items":results,"browser_ui_verified":False,"commercially_qualified":0}
