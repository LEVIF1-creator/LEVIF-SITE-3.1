import subprocess,sys,json,tempfile,shutil
from pathlib import Path
def build(output):
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as d:
        subprocess.run([sys.executable,str(Path(__file__).with_name("apps_205_240.py")),d],check=True,timeout=300,env={**__import__('os').environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'})
        p=Path(d)
        rows=json.loads((p/"manifest.json").read_text(encoding="utf8"))
        for f in p.glob("*.zip"):
            tmp=output/(f.name+".tmp");shutil.copyfile(f,tmp);tmp.replace(output/f.name)
        shutil.copyfile(p/"manifest.json",output/"manifest.json")
        return {"candidates":len(rows),"status":"fixture_tests_passed_pending_business_validation"}


# Local web editions share the existing approved functional contract, not a new function.
WEBAPP_SERVER="\"\"\"Local-only CSV workbench. No remote services or persistent user uploads.\"\"\"\nimport argparse, http.server, json, secrets, subprocess, sys, tempfile, webbrowser\nfrom pathlib import Path\nROOT=Path(__file__).resolve().parent\nMAX_INPUT=256*1024\nMAX_OUTPUT=4*1024*1024\n\ndef make_server(port=0):\n    token=secrets.token_urlsafe(32)\n    class Handler(http.server.BaseHTTPRequestHandler):\n        def log_message(self,*args):pass\n        def setup(self):\n            super().setup()\n            self.connection.settimeout(15)\n        def local_host(self):\n            return self.headers.get(\"Host\")==f\"127.0.0.1:{self.server.server_port}\"\n        def send_data(self,status,body,mime=\"application/json; charset=utf-8\"):\n            if isinstance(body,str):body=body.encode(\"utf8\")\n            self.send_response(status)\n            self.send_header(\"Content-Type\",mime)\n            self.send_header(\"Content-Length\",str(len(body)))\n            self.send_header(\"Cache-Control\",\"no-store\")\n            self.send_header(\"X-Content-Type-Options\",\"nosniff\")\n            self.send_header(\"Referrer-Policy\",\"no-referrer\")\n            self.send_header(\"X-Frame-Options\",\"DENY\")\n            self.send_header(\"Content-Security-Policy\",\"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'\")\n            self.end_headers()\n            self.wfile.write(body)\n        def error(self,status,message):\n            self.send_data(status,json.dumps({\"error\":message},ensure_ascii=False))\n        def do_GET(self):\n            if not self.local_host():return self.error(403,\"Hôte refusé\")\n            if self.path==\"/\":\n                return self.send_data(200,(ROOT/\"index.html\").read_text(encoding=\"utf8\").replace(\"__LOCAL_TOKEN__\",token),\"text/html; charset=utf-8\")\n            if self.path==\"/app.js\":\n                return self.send_data(200,(ROOT/\"app.js\").read_bytes(),\"text/javascript; charset=utf-8\")\n            if self.path==\"/example\":\n                return self.send_data(200,(ROOT/\"example.csv\").read_bytes(),\"text/plain; charset=utf-8\")\n            self.error(404,\"Page inconnue\")\n        def do_POST(self):\n            if self.path!=\"/run\":return self.error(404,\"Page inconnue\")\n            origin=f\"http://127.0.0.1:{self.server.server_port}\"\n            if not self.local_host() or self.headers.get(\"Origin\")!=origin or not secrets.compare_digest(self.headers.get(\"X-Local-Token\",\"\"),token):\n                return self.error(403,\"Requête locale non autorisée\")\n            if self.headers.get(\"Transfer-Encoding\") or self.headers.get(\"Content-Type\")!=\"text/plain;charset=UTF-8\":\n                return self.error(415,\"Format CSV attendu\")\n            try:\n                size=int(self.headers.get(\"Content-Length\",\"-1\"))\n                if not 0<size<=MAX_INPUT:return self.error(413,\"CSV limité à 256 Kio\")\n                data=self.rfile.read(size)\n                if len(data)!=size:raise ValueError(\"incomplete\")\n                text=data.decode(\"utf-8-sig\")\n                if text.count(\"\\n\")>2001:return self.error(413,\"CSV limité à 2 000 lignes environ\")\n            except (ValueError,OSError):return self.error(400,\"Entrée CSV invalide\")\n            try:\n                with tempfile.TemporaryDirectory() as d:\n                    directory=Path(d)\n                    source=directory/\"input.csv\"\n                    result=directory/\"output.csv\"\n                    source.write_bytes(data)\n                    proc=subprocess.run([sys.executable,\"-I\",str(ROOT/\"app.py\"),str(source),str(result)],cwd=directory,timeout=30,capture_output=True)\n                    if proc.returncode or not result.is_file():return self.error(422,\"Colonnes ou données invalides pour ce traitement\")\n                    if result.stat().st_size>MAX_OUTPUT:return self.error(413,\"Résultat trop volumineux\")\n                    return self.send_data(200,result.read_bytes(),\"text/csv; charset=utf-8\")\n            except (OSError,subprocess.SubprocessError):return self.error(503,\"Traitement indisponible\")\n    return http.server.HTTPServer((\"127.0.0.1\",port),Handler)\n\nif __name__==\"__main__\":\n    parser=argparse.ArgumentParser()\n    parser.add_argument(\"--port\",type=int,default=0)\n    parser.add_argument(\"--no-browser\",action=\"store_true\")\n    args=parser.parse_args()\n    with make_server(args.port) as server:\n        url=f\"http://127.0.0.1:{server.server_port}/\"\n        print(\"LEVIF FLUX — \"+url,flush=True)\n        if not args.no_browser:webbrowser.open(url)\n        try:server.serve_forever()\n        except KeyboardInterrupt:pass\n"
WEBAPP_PAGE="<!doctype html>\n<html lang=\"fr\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><meta name=\"local-token\" content=\"__LOCAL_TOKEN__\"><title>LEVIF FLUX — Atelier CSV</title>\n<style>body{margin:0;background:#f4f4f0;color:#171a1a;font:16px system-ui,sans-serif}main{max-width:900px;margin:auto;padding:28px}h1{font-size:clamp(25px,4vw,36px)}section{background:white;padding:20px;margin:18px 0;border:1px solid #d8d8d2;border-radius:10px}textarea{box-sizing:border-box;width:100%;min-height:180px;padding:12px;font:14px monospace}button{padding:10px 14px;margin:6px 6px 6px 0;border:1px solid #333;background:#fff;border-radius:5px;color:#171a1a;cursor:pointer}button.primary{background:#202824;color:white}button:disabled{opacity:.5}#status{min-height:24px}label{display:block;margin:10px 0}small{color:#555}code{overflow-wrap:anywhere}</style></head>\n<body><main><small>LEVIF / FLUX • Application locale</small><h1>__TITLE__</h1><p>Importer les données, exécuter le traitement et récupérer le résultat CSV. Aucune connexion externe requise.</p><section><h2>1. Données</h2><p>Colonnes attendues : <code>__INPUT__</code></p><label for=\"file\">Importer un fichier CSV (256 Kio maximum)</label><input id=\"file\" type=\"file\" accept=\".csv,text/csv\"><p><button id=\"sample\">Charger un exemple</button></p><label for=\"data\">Données CSV</label><textarea id=\"data\" spellcheck=\"false\"></textarea><button class=\"primary\" id=\"run\">Exécuter le traitement</button><p id=\"status\" role=\"status\" aria-live=\"polite\"></p></section><section><h2>2. Résultat</h2><p>Colonnes : <code>__OUTPUT__</code></p><label for=\"result\">Résultat CSV</label><textarea id=\"result\" readonly></textarea><button id=\"download\" disabled>Exporter le CSV</button></section><small>Les fichiers de travail temporaires sont supprimés après traitement. Vérifiez le résultat avant usage métier.</small></main><script src=\"/app.js\" defer></script></body></html>"
WEBAPP_JS="\"use strict\";\nconst $=id=>document.getElementById(id);\nlet result=\"\";\nfunction status(s){$(\"status\").textContent=s;}\nfunction reset(){result=\"\";$(\"result\").value=\"\";$(\"download\").disabled=true;}\n$(\"file\").addEventListener(\"change\",async()=>{reset();const f=$(\"file\").files[0];if(!f)return;if(f.size>262144){status(\"Fichier trop volumineux\");return;}try{$(\"data\").value=await f.text();status(\"Fichier chargé\");}catch{status(\"Lecture impossible\");}});\n$(\"data\").addEventListener(\"input\",reset);\n$(\"sample\").addEventListener(\"click\",async()=>{reset();try{const r=await fetch(\"/example\");if(!r.ok)throw Error();$(\"data\").value=await r.text();status(\"Exemple chargé\");}catch{status(\"Exemple indisponible\");}});\n$(\"run\").addEventListener(\"click\",async()=>{reset();$(\"run\").disabled=true;status(\"Traitement en cours…\");try{const r=await fetch(\"/run\",{method:\"POST\",headers:{\"Content-Type\":\"text/plain;charset=UTF-8\",\"X-Local-Token\":document.querySelector('meta[name=\"local-token\"]').content},body:$(\"data\").value});if(!r.ok){const e=await r.json();throw Error(e.error||\"Traitement refusé\");}result=await r.text();$(\"result\").value=result;$(\"download\").disabled=false;status(\"Traitement terminé\");}catch(e){status(e.message||\"Traitement impossible\");}finally{$(\"run\").disabled=false;}});\n$(\"download\").addEventListener(\"click\",()=>{if(!result)return;const url=URL.createObjectURL(new Blob([result],{type:\"text/csv;charset=utf-8\"}));const a=document.createElement(\"a\");a.href=url;a.download=\"flux-resultat.csv\";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});\n"

# Original V1 bytes stay accepted; this version fixes async source/result races.
WEBAPP_JS_SAFE='"use strict";\nconst $=id=>document.getElementById(id);\nlet generation=0,result="",resultInput=null,controller=null,busy=false;\nfunction status(s){$("status").textContent=s;}\nfunction controls(){ $("run").disabled=busy||!$("data").value.trim(); $("download").disabled=!result||resultInput!==$("data").value; $("run").setAttribute("aria-busy",String(busy)); }\nfunction invalidate(){generation++;if(controller){controller.abort();controller=null;}busy=false;result="";resultInput=null;$("result").value="";controls();return generation;}\nfunction start(clearInput){const job=invalidate();if(clearInput)$("data").value="";busy=true;controls();return job;}\nfunction finish(job){if(job===generation){controller=null;busy=false;controls();}}\n$("data").addEventListener("input",()=>{invalidate();$("file").value="";status("Données modifiées : recalcul nécessaire.");});\n$("file").addEventListener("change",async()=>{const f=$("file").files[0];const job=start(true);if(!f){status("Aucun fichier sélectionné.");finish(job);return;}if(f.size>262144){status("Fichier trop volumineux (256 Kio maximum).");finish(job);return;}status("Lecture du fichier…");try{const input=await f.text();if(job!==generation)return;$("data").value=input;status("Fichier chargé.");}catch{if(job===generation)status("Lecture impossible : choisissez un autre fichier.");}finally{finish(job);}});\n$("sample").addEventListener("click",async()=>{const job=start(true);$("file").value="";controller=new AbortController();status("Chargement de l’exemple…");try{const r=await fetch("/example",{signal:controller.signal});if(!r.ok)throw Error();const input=await r.text();if(job!==generation)return;$("data").value=input;status("Exemple chargé.");}catch{if(job===generation)status("Exemple indisponible.");}finally{finish(job);}});\n$("run").addEventListener("click",async()=>{if(busy||!$("data").value.trim())return;const input=$("data").value;const job=start(false);controller=new AbortController();status("Traitement en cours…");try{const r=await fetch("/run",{method:"POST",signal:controller.signal,headers:{"Content-Type":"text/plain;charset=UTF-8","X-Local-Token":document.querySelector(\'meta[name="local-token"]\').content},body:input});if(!r.ok){const e=await r.json();throw Error(e.error||"Traitement refusé");}const data=await r.text();if(job!==generation||input!==$("data").value)return;result=data;resultInput=input;$("result").value=data;status("Traitement terminé.");}catch(e){if(job===generation)status(e.message||"Traitement impossible.");}finally{finish(job);}});\n$("download").addEventListener("click",()=>{if(!result||resultInput!==$("data").value){invalidate();status("Données modifiées : recalcul nécessaire.");return;}const url=URL.createObjectURL(new Blob([result],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="flux-resultat.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});\ncontrols();\n'
WEBAPP_UI_HARNESS='const fs=require(\'node:fs\'),vm=require(\'node:vm\'),assert=require(\'node:assert/strict\');\nconst source=fs.readFileSync(0,\'utf8\');\nconst elements={};for(const id of [\'status\',\'file\',\'sample\',\'data\',\'result\',\'run\',\'download\'])elements[id]={value:\'\',files:[],disabled:false,textContent:\'\',handlers:{},attrs:{},addEventListener(e,fn){this.handlers[e]=fn;},setAttribute(k,v){this.attrs[k]=v;}};\nconst requests=[];let downloads=0;\nconst ctx={AbortController,document:{getElementById:id=>elements[id],querySelector:()=>({content:\'X\'}),createElement:()=>({click(){downloads++;}})},fetch:(url,opts)=>new Promise(resolve=>requests.push({url,opts,resolve})),Blob,URL:{createObjectURL:()=>"blob:fixture",revokeObjectURL:()=>{}},setTimeout:()=>{}};\nvm.runInNewContext(source,ctx);const e=elements, input=v=>{e.data.value=v;return e.data.handlers.input();};\nconst wait=()=>new Promise(r=>setImmediate(r));const response=v=>({ok:true,text:async()=>v});\n(async()=>{\nassert(e.run.disabled);input(\'old\');const old=e.run.handlers.click();assert.equal(requests[0].opts.body,\'old\');input(\'new\');assert(requests[0].opts.signal.aborted);requests[0].resolve(response(\'OLD\'));await old;assert.equal(e.result.value,\'\');assert(e.download.disabled);\nconst fresh=e.run.handlers.click();requests[1].resolve(response(\'NEW\'));await fresh;assert.equal(e.result.value,\'NEW\');assert(!e.download.disabled);e.download.handlers.click();assert.equal(downloads,1);\n// Programmatic edits cannot export an older result even without an input event.\ne.data.value=\'unexpected\';e.download.handlers.click();assert.equal(downloads,1);assert(e.download.disabled);\nlet resolveFile;e.file.files=[{size:10,text:()=>new Promise(r=>resolveFile=r)}];const read=e.file.handlers.change();assert(e.run.disabled);input(\'manual\');resolveFile(\'OLD_FILE\');await read;assert.equal(e.data.value,\'manual\');\ne.file.files=[{size:262145,text:async()=>{throw Error(\'must not read\')}}];await e.file.handlers.change();assert.equal(e.data.value,\'\');assert(e.run.disabled);assert(e.download.disabled);\ninput(\'source\');const sample=e.sample.handlers.click();assert(e.run.disabled);input(\'replacement\');requests[2].resolve(response(\'OLD_SAMPLE\'));await sample;assert.equal(e.data.value,\'replacement\');\nconst fail=e.run.handlers.click();requests[3].resolve({ok:false,json:async()=>({error:\'Entrée refusée\'})});await fail;assert(e.download.disabled);assert.equal(e.status.textContent,\'Entrée refusée\');assert(!e.run.disabled);\nconsole.log(\'PASS 7 offline UI state scenarios\');})().catch(err=>{console.error(err);process.exitCode=1;});\n'

CURATED_APP_TITLES={
 'PURCHASE-THREE-WAY-MATCH':'Rapprochement commandes, réceptions et factures',
 'FIFO-STOCK-ISSUE-COST':'Valorisation FIFO des sorties de stock',
 'AMOUNT-TOLERANCE-RECONCILIATION':'Rapprochement de montants avec tolérance',
 'STOCK-MOVEMENT-LEDGER':'Suivi des mouvements de stock',
 'SERVICE-APPOINTMENT-CONFLICTS':'Contrôle des conflits de rendez-vous',
 'MULTILEVEL-BOM-EXPLOSION':'Calcul des besoins de composants',
 'MACHINE-DOWNTIME-UNION':'Mesure des temps d’arrêt machine',
 'SHIPMENT-WEIGHT-BINNING':'Répartition des colis par poids',
 'RECURRING-SERVICE-CALENDAR':'Calendrier des interventions récurrentes',
 'INVOICE-INSTALLMENT-SCHEDULE':'Échéancier de factures',
 'REGISTER-MEMBERSHIP-RECONCILIATION':'Rapprochement de registres',
 'REGISTER-VERSION-CHECK':'Contrôle des versions de registres',
 'CONDITIONAL-TRACE-CHECK':'Contrôle des justificatifs',
 'OPEN-REVIEW-DEADLINE':'Suivi des revues en retard',
 'PROJECT-DEPENDENCY-SCHEDULE':'Planification des tâches dépendantes',
 'FEFO-LOT-PICKING':'Préparation des stocks par péremption',
 'LOT-TRACEABILITY-IMPACT':'Traçabilité des lots concernés',
 'PACKING-CARTON-ALLOCATION':'Calcul des cartons nécessaires',
 'SUPPLIER-BID-LANDED-COST':'Comparaison des offres fournisseurs',
 'PAYMENT-RECONCILIATION':'Rapprochement des paiements',
 'CUSTOMER-REPEAT-ORDER-COHORT':'Analyse des commandes répétées',
 'DECLARED-REFERENCE-CONFLICT':'Contrôle des déclarations contradictoires',
}

def safe_webapp_server():
    pairs=(
        ('import argparse, http.server, json, secrets, subprocess, sys, tempfile, webbrowser','import argparse, http.server, json, secrets, subprocess, sys, tempfile, webbrowser, csv, io, unicodedata, re'),
        ('                if text.count("\\n")>2001:return self.error(413,"CSV limité à 2 000 lignes environ")','                reader=csv.reader(io.StringIO(text,newline=""),strict=True)\n                header=next(reader,None)\n                if not header:return self.error(422,"Colonnes CSV manquantes")\n                for i,row in enumerate(reader):\n                    if i>=2000:return self.error(413,"CSV limité à 2 000 lignes")\n                    if len(row)!=len(header) or any(len(v)>200 or any(ord(c)<32 or ord(c)==127 for c in v) or unicodedata.normalize("NFKC",v.lstrip()).startswith(("=","+","-","@")) or re.search(r"[;,]\\s*[=+@-]",unicodedata.normalize("NFKC",v)) for v in row):\n                        return self.error(422,"Donnée CSV invalide ou préfixe de formule refusé")'),
        ('except (ValueError,OSError):return self.error(400,"Entrée CSV invalide")','except (ValueError,OSError,csv.Error):return self.error(400,"Entrée CSV invalide")'),
        ('                    return self.send_data(200,result.read_bytes(),"text/csv; charset=utf-8")','                    payload=result.read_bytes()\n                    for row in csv.reader(io.StringIO(payload.decode("utf-8-sig"),newline=""),strict=True):\n                        for v in row:\n                            normalized=unicodedata.normalize("NFKC",v.lstrip())\n                            if any(ord(c)<32 or ord(c)==127 for c in v) or re.search(r"[;,]\\s*[=+@-]",normalized) or (normalized.startswith(("=","+","-","@")) and not re.fullmatch(r"-[0-9]+(?:\\.[0-9]+)?",normalized)):\n                                return self.error(422,"Résultat CSV non sûr pour export")\n                    return self.send_data(200,payload,"text/csv; charset=utf-8")'),
        ('except (OSError,subprocess.SubprocessError):return self.error(503,"Traitement indisponible")','except (OSError,ValueError,csv.Error,subprocess.SubprocessError):return self.error(503,"Traitement indisponible")'),
    )
    code=WEBAPP_SERVER
    for old,new in pairs:
        if code.count(old)!=1:raise ValueError('server template mismatch')
        code=code.replace(old,new,1)
    return code

def safe_ui_members(sku,spec,original):
    import html,build_utilities
    members=dict(original)
    if members.get('app.js')!=WEBAPP_JS.encode('utf8'):raise ValueError('unsupported UI revision')
    name=next((k for k,v in build_utilities.CURATED_WORKFLOWS.items() if v==spec),None)
    title=CURATED_APP_TITLES.get(name) or (build_utilities.PROFESSION_WORKFLOW_GUIDES[name][0] if name in build_utilities.PROFESSION_WORKFLOW_GUIDES else 'Atelier CSV métier')
    page=members['index.html'].decode('utf8')
    old_title='Atelier CSV — '+sku.removeprefix('FLUX-PY-').replace('-',' ')
    page=page.replace(html.escape(old_title),html.escape(title),1).replace('<title>LEVIF FLUX — Atelier CSV</title>','<title>LEVIF FLUX — '+html.escape(title)+'</title>')
    page=page.replace('</style>','button{min-height:44px}button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid #264a91;outline-offset:3px}input[type=file]{max-width:100%}textarea{font-size:16px}button:disabled{opacity:1;color:#666;background:#eee} @media(max-width:480px){main{padding:12px}section{padding:12px}}</style>')
    members['index.html']=page.encode('utf8');members['app.js']=WEBAPP_JS_SAFE.encode('utf8');members['server.py']=safe_webapp_server().encode('utf8')
    members['README.txt']+=('\nLe résultat est lié aux données actuellement affichées. Modifier les données ou choisir un fichier invalide désactive l’export ; relancer le calcul pour obtenir le nouveau résultat. CSV UTF-8 : 2 000 lignes maximum, cellules jusqu’à 200 caractères, pas de préfixe de formule ni caractère de contrôle dans les données sources. Les résultats négatifs calculés restent autorisés. La fermeture du navigateur n’arrête pas le serveur local.\n').encode('utf8')
    return members

def verify_ui_state(members):
    node=shutil.which('node')
    if not node:raise ValueError('Node runtime unavailable')
    if members.get('app.js')!=WEBAPP_JS_SAFE.encode('utf8'):raise ValueError('unexpected UI source')
    result=subprocess.run([node,'-e',WEBAPP_UI_HARNESS],input=members['app.js'],capture_output=True,timeout=20,check=True)
    if result.stdout.strip()!=b'PASS 7 offline UI state scenarios':raise ValueError('UI state acceptance failed')
    return 7

def webapp_members(sku,spec):
    import html,build_utilities
    header,columns,fixture,expected,body=spec
    # Stable edition bytes: no time, host path or mutable public title in the archive.
    title="Atelier CSV — "+sku.removeprefix("FLUX-PY-").replace("-"," ")
    page=WEBAPP_PAGE.replace("__TITLE__",html.escape(title)).replace("__INPUT__",html.escape(header)).replace("__OUTPUT__",html.escape(columns))
    return {name:value.encode("utf8") for name,value in {
        "app.py":build_utilities.source(header,columns,body),
        "example.csv":header+"\n"+fixture,
        "server.py":WEBAPP_SERVER,"index.html":page,"app.js":WEBAPP_JS,
        "START.bat":"@echo off\r\ncd /d \"%~dp0\"\r\npy -3.12 server.py\r\npause\r\n",
        "README.txt":"LEVIF FLUX — édition web locale du produit "+sku+"\nPython 3.12 requis. Extraire le ZIP puis lancer START.bat. Sous Linux/macOS : python3 server.py. Interface accessible uniquement sur 127.0.0.1; aucun serveur distant, compte ou abonnement. Fermer le terminal pour arrêter. Import CSV de 256 Kio maximum. Exemple fourni; résultats à vérifier. Recette navigateur et revue commerciale requises."
    }.items()}

def fixture_http_request(opener,url,data,headers):
    """Retry one transient Windows loopback disconnect, never an HTTP result."""
    import urllib.request,urllib.error
    for attempt in range(2):
        try:
            with opener.open(urllib.request.Request(url,data=data,headers=headers),timeout=40) as response:
                return response.status,response.read()
        except urllib.error.HTTPError as error:
            return error.code,error.read()
        except OSError as error:
            cause=error.reason if isinstance(error,urllib.error.URLError) else error
            if attempt or getattr(cause,"winerror",None) not in (10053,10054):raise

def verify_webapp(path,sku,spec,analysis_contract=None):
    """Test exact trusted archive members via HTTP; do not execute arbitrary ZIP code."""
    import csv,io,re,threading,urllib.request,urllib.error,zipfile
    expected=analysis_members(sku,spec,analysis_contract) if analysis_contract is not None else webapp_members(sku,spec)
    with zipfile.ZipFile(path) as z:
        def matches(members):return sorted(z.namelist())==sorted(members) and all(z.read(n)==data for n,data in members.items())
        if not matches(expected):
            if analysis_contract is not None:raise ValueError("web edition differs from trusted generator")
            expected=safe_ui_members(sku,spec,expected)
            if not matches(expected):raise ValueError("web edition differs from trusted generator")
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d)
        for name,data in expected.items():(folder/name).write_bytes(data)
        # The exact trusted generator bytes were verified above. Execute in a
        # private namespace instead of runpy, which mutates process-global
        # sys.argv/sys.modules and is unsafe in parallel qualification workers.
        source=folder/"server.py"
        module={"__name__":"flux_local_fixture","__file__":str(source),"__package__":None}
        exec(compile(expected["server.py"],str(source),"exec"),module)
        with module["make_server"]() as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            base=f"http://127.0.0.1:{server.server_port}"
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def request(path,data=None,token=None,origin=None,host=None):
                headers={}
                if data is not None:headers.update({"Content-Type":"text/plain;charset=UTF-8","Origin":origin or base})
                if token:headers["X-Local-Token"]=token
                if host:headers["Host"]=host
                return fixture_http_request(opener,base+path,data,headers)
            try:
                status,page=request("/")
                if status!=200:raise ValueError("interface unavailable")
                token=re.search(rb'name="local-token" content="([A-Za-z0-9_-]+)"',page).group(1).decode()
                if request("/app.js")!=(200,expected["app.js"]):raise ValueError("script unavailable")
                if request("/example")!=(200,expected["example.csv"]):raise ValueError("example unavailable")
                status,result=request("/run",expected["example.csv"],token)
                if status!=200 or list(csv.reader(io.StringIO(result.decode("utf8"))))!=[spec[1].split(",")]+spec[3]:
                    raise ValueError("HTTP functional mismatch")
                if request("/run",b"bad\n1\n",token)[0]!=422:raise ValueError("invalid input accepted")
                if request("/run",expected["example.csv"])[0]!=403:raise ValueError("missing token accepted")
                if request("/run",expected["example.csv"],token,"https://example.invalid")[0]!=403:raise ValueError("foreign origin accepted")
                if request("/",host="example.invalid")[0]!=403:raise ValueError("foreign host accepted")
                if request("/app.py")[0]!=404:raise ValueError("source route exposed")
                if expected["app.js"]==WEBAPP_JS_SAFE.encode('utf8'):
                    header=spec[0];row=next(csv.reader(io.StringIO(spec[2])))
                    for unsafe in ('=1+1','＝1+1','X;=1+1','X；＝1+1'):
                        row[0]=unsafe;source=io.StringIO(newline="");csv.writer(source).writerows([header.split(','),row])
                        if request("/run",source.getvalue().encode('utf8'),token)[0]!=422:raise ValueError('formula input accepted')
                    if request("/run",(header+'\n'+','.join(row[:-1])+',"9').encode('utf8'),token)[0]!=400:raise ValueError('malformed CSV accepted')
                    source=io.StringIO(newline="");csv.writer(source,lineterminator='\r').writerows([header.split(',')]+[['A']+['1']*(len(row)-1)]*2001)
                    if request("/run",source.getvalue().encode('utf8'),token)[0]!=413:raise ValueError('record cap bypassed')
                if analysis_contract is not None:
                    from titan_unique import oracle
                    rows=list(csv.DictReader(io.StringIO(expected["example.csv"].decode("utf8"))))
                    roles=spec[0].split(",")[2:]
                    want=[["group_id","record_id","result"]]+[
                        [r["group_id"].strip(),r["record_id"].strip(),str(oracle(analysis_contract["expression"],{k:int(r[k]) for k in roles}))] for r in rows]
                    code,data=request("/detail",expected["example.csv"],token)
                    if code!=200 or list(csv.reader(io.StringIO(data.decode("utf8"))))!=want:
                        raise ValueError("HTTP detail mismatch")
                    if request("/detail",b"bad\n1\n",token)[0]!=422:raise ValueError("invalid detail accepted")
                    if request("/detail",expected["example.csv"])[0]!=403:raise ValueError("missing detail token accepted")
                    if request("/detail",expected["example.csv"],token,"https://example.invalid")[0]!=403:raise ValueError("foreign detail origin accepted")
                    if request("/detail.py")[0]!=404:raise ValueError("detail source exposed")
            finally:
                server.shutdown()
                thread.join(timeout=5)
    checks=["interface_http","javascript_served","example_served","expected_output_http","invalid_input_rejected","token_required","origin_restricted","host_restricted","no_source_route"]
    if expected["app.js"]==WEBAPP_JS_SAFE.encode('utf8'):checks.extend(['formula_input_rejected','malformed_csv_rejected','record_cap_verified'])
    if analysis_contract is not None:checks.extend(["independent_detail_output","detail_invalid_input_rejected","detail_token_required","detail_origin_restricted","detail_source_not_exposed"])
    return checks

def ui_revision_version(edition):
    import re
    if re.fullmatch(r'FLUX-PY-INNOV-[A-F0-9]{64}-WEBAPP-V1',edition):return 'websafe2'
    if re.fullmatch(r'FLUX-PY-[A-Z0-9-]{1,110}-SITE-V1',edition):return 'sitesafe2'
    if re.fullmatch(r'FLUX-PY-[A-Z0-9-]{1,110}-MAKE-V1',edition):return 'makecall2'
    raise ValueError('invalid edition identity')

def ui_revision_path(state,edition):
    import archive_key_windows as keys,factory_control as control
    version=ui_revision_version(edition)
    target=control.private_staging_root(state,Path(__file__).resolve().parents[2])[0]
    return keys.private_path(target.parent/'product-technical-revisions'/(edition+'-'+version+'.zip'))

def prepare_ui_revision(raw,sku,spec,original_digest,inspect,privacy_gate):
    import hashlib,io,zipfile
    if hashlib.sha256(raw).hexdigest()!=original_digest:raise ValueError('old archive digest mismatch')
    original=webapp_members(sku,spec);safe=safe_ui_members(sku,spec,original)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        privacy_gate(z)
        if sorted(z.namelist())==sorted(safe) and all(z.read(k)==v for k,v in safe.items()):return None
        if sorted(z.namelist())!=sorted(original) or any(z.read(k)!=v for k,v in original.items()) or z.testzip():raise ValueError('unrecognized source archive')
    result=io.BytesIO()
    with zipfile.ZipFile(result,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in sorted(safe.items()):
            info=zipfile.ZipInfo(k,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,v)
    data=result.getvalue()
    # Verify actual generated candidate through the existing HTTP acceptance
    # and seven independent UI state scenarios. No browser claim is made.
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'candidate.zip';path.write_bytes(data);inspect(path)
        with zipfile.ZipFile(path) as z:privacy_gate(z)
        checks=verify_webapp(path,sku,spec)
    return data,len(checks),verify_ui_state(safe)

def upgrade_existing_ui(db,state,source,sku,spec,digest,inspect,privacy_gate):
    return upgrade_ui_artifact(db,state,source,digest,lambda raw:prepare_ui_revision(raw,sku,spec,digest,inspect,privacy_gate))

def upgrade_ui_artifact(db,state,source,digest,prepare):
    import archive_key_windows as keys,hashlib,time,zipfile
    edition=source.stem;now=int(time.time())
    db.execute('CREATE TABLE IF NOT EXISTS product_technical_revisions(edition TEXT PRIMARY KEY,original_digest TEXT,candidate_digest TEXT NOT NULL DEFAULT "",status TEXT NOT NULL,format_checks INTEGER NOT NULL DEFAULT 0,acceptance_checks INTEGER NOT NULL DEFAULT 0,updated_at INTEGER NOT NULL)')
    prior=db.execute('SELECT original_digest,candidate_digest,status,updated_at FROM product_technical_revisions WHERE edition=?',(edition,)).fetchone()
    try:
        dest=ui_revision_path(state,edition)
        if prior and prior[0]==digest and prior[2]=='technical_passed' and dest.is_file() and hashlib.sha256(keys.bounded(dest,8*1024**2)).hexdigest()==prior[1]:return False
        if prior and prior[0]==digest and prior[2]=='already_safe':return False
        if prior and prior[0]==digest and prior[2]=='review_required' and 0<=now-prior[3]<86400:return False
        if source.resolve()!=source or not 0<source.stat().st_size<=8*1024**2:return False
        raw=source.read_bytes();prepared=prepare(raw)
        if prepared is None:
            with db:db.execute('INSERT OR REPLACE INTO product_technical_revisions VALUES(?,?,?,?,?,?,?)',(edition,digest,'','already_safe',0,0,now))
            return False
        data,http_checks,ui_checks=prepared;candidate=hashlib.sha256(data).hexdigest()
        if not dest.exists():
            try:keys.secure_create(dest,data)
            except FileExistsError:pass
        if hashlib.sha256(keys.bounded(dest,8*1024**2)).hexdigest()!=candidate or hashlib.sha256(source.read_bytes()).hexdigest()!=digest:raise ValueError('candidate/source changed')
        with db:db.execute('INSERT OR REPLACE INTO product_technical_revisions VALUES(?,?,?,?,?,?,?)',(edition,digest,candidate,'technical_passed',http_checks,ui_checks,now))
    except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError):
        with db:db.execute('INSERT OR REPLACE INTO product_technical_revisions VALUES(?,?,?,?,?,?,?)',(edition,digest,'','review_required',0,0,now))
    return True

def ui_revision_receipts(state):
    import sqlite3,archive_key_windows as keys,hashlib,re
    state=Path(state).resolve();db_path=state/'titan-queue.db';rows=[]
    if db_path.resolve()!=db_path or not db_path.is_file():return rows
    from contextlib import closing
    try:
        with closing(sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True,timeout=2)) as db:
            receipts=db.execute('SELECT edition,original_digest,candidate_digest,format_checks,acceptance_checks,updated_at FROM product_technical_revisions WHERE status="technical_passed" ORDER BY updated_at DESC LIMIT 1000').fetchall()
        for edition,old,new,http,ui,updated in receipts:
            try:
                if any(not isinstance(d,str) or not re.fullmatch(r'[a-f0-9]{64}',d) for d in (old,new)) or old==new:continue
                version=ui_revision_version(edition)
                if (http,ui)!={'websafe2':(12,7),'sitesafe2':(9,7),'makecall2':(4,11)}[version]:continue
                candidate=ui_revision_path(state,edition);version=ui_revision_version(edition)
                root=state/'output'/{'websafe2':'local-webapps','sitesafe2':'static-sites','makecall2':'make-editions'}[version];original=root/(edition+'.zip')
                if root.resolve()!=root:continue
                if original.resolve()!=original or not original.is_file() or not 0<original.stat().st_size<=8*1024**2:continue
                if hashlib.sha256(original.read_bytes()).hexdigest()!=old or hashlib.sha256(keys.bounded(candidate,8*1024**2)).hexdigest()!=new:continue
                rows.append((edition,old,new,http,ui,updated))
            except (OSError,ValueError,TypeError):continue
    except (OSError,ValueError,TypeError,sqlite3.Error):pass
    return rows

def ui_revision_snapshot(state,now):
    rows=ui_revision_receipts(state)
    if not rows:return None
    formats=[sum(ui_revision_version(row[0])==v for row in rows) for v in ('websafe2','sitesafe2','makecall2')]
    return {'v':1,'kind':'product_revision','t':int(now),'passed':len(rows),'formats':formats,'receipt':list(rows[int(now//900)%len(rows)][:5])}

def private_ui_candidates(state):
    return [(edition,ui_revision_version(edition),new,ui_revision_path(state,edition)) for edition,old,new,http,ui,updated in ui_revision_receipts(state)]

def produce_webapps(db,state,inspect,privacy_gate,limit=5,*,revision_only=False):
    """Produce bounded, resumable editions from existing verified innovation ZIPs."""
    import hashlib,os,re,time,zipfile,build_utilities,titan_queue,titan_innovation
    state=Path(state)
    out=state/"output"/"local-webapps"
    out.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(state).free<2*1024**3:return {"status":"low_disk","new":0,"verified_editions":0}
    titan_queue.init(db)
    db.execute("""CREATE TABLE IF NOT EXISTS webapp_editions(
        sku TEXT PRIMARY KEY, digest TEXT, attempts INTEGER NOT NULL DEFAULT 0,
        retry_after REAL NOT NULL DEFAULT 0, error TEXT)""")
    db.commit()
    built={r[0] for r in db.execute("SELECT artifact_sha256 FROM titan_tasks WHERE state='built'")}
    results=[];revision_attempted=False
    titan_innovation.load_approved(db,build_utilities.PROGRAMS)
    grouped=analysis_contracts(db)
    # Specialized analysis editions have priority, but share the same bounded budget.
    candidates=[(sku,build_utilities.PROGRAMS[sku],contract) for sku,contract in grouped.items() if sku in build_utilities.PROGRAMS]
    candidates.extend((sku,spec,None) for sku,spec in sorted(build_utilities.PROGRAMS.items()))
    for sku,spec,contract in candidates:
        if len(results)>=max(1,min(10,limit)):break
        if not re.fullmatch(r"FLUX-PY-INNOV-[A-F0-9]{64}",sku):continue
        edition=sku+("-ANALYSIS-V1" if contract is not None else "-WEBAPP-V1")
        dest=out/(edition+".zip")
        old=db.execute("SELECT digest,attempts,retry_after FROM webapp_editions WHERE sku=?",(edition,)).fetchone()
        if old and old[0] and dest.is_file() and not dest.is_symlink() and hashlib.sha256(dest.read_bytes()).hexdigest()==old[0]:
            # Bound old-app improvement to one attempt per factory cycle. Do
            # not overwrite a published archive or change its SKU/digest.
            if contract is None and not revision_attempted and (revision_only or (os.name=='nt' and os.environ.get('GITHUB_ACTIONS')!='true')):
                revision_attempted=upgrade_existing_ui(db,state,dest,sku,spec,old[0],inspect,privacy_gate)
            continue
        if revision_only:continue  # Never manufacture a missing edition in the revision pass.
        if old and (old[1]>=5 or old[2]>time.time()):continue
        source=state/"output"/"utilities"/(sku+".zip")
        if not source.is_file() or source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() not in built:continue
        attempts=(old[1] if old else 0)+1
        try:
            inspect(source)
            members=analysis_members(sku,spec,contract) if contract is not None else safe_ui_members(sku,spec,webapp_members(sku,spec))
            if contract is None:verify_ui_state(members)
            with zipfile.ZipFile(source) as z:
                privacy_gate(z)
                if z.read("app.py")!=members["app.py"] or z.read("example.csv")!=members["example.csv"]:
                    raise ValueError("base archive mismatch")
            with tempfile.TemporaryDirectory(dir=out) as d:
                staged=Path(d)/dest.name
                with zipfile.ZipFile(staged,"w",zipfile.ZIP_DEFLATED) as z:
                    for name,data in members.items():z.writestr(name,data)
                inspect(staged)
                with zipfile.ZipFile(staged) as z:privacy_gate(z)
                # Reuse an existing identical edition, never replace a different ZIP.
                if dest.is_symlink():raise ValueError("unsafe destination")
                if dest.exists():
                    verify_webapp(dest,sku,spec,contract)
                else:
                    verify_webapp(staged,sku,spec,contract)
                    try:os.link(staged,dest)
                    except FileExistsError:raise ValueError("concurrent edition")
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
            with db:db.execute("INSERT OR REPLACE INTO webapp_editions VALUES(?,?,0,0,NULL)",(edition,digest))
            results.append({"sku":edition,"status":"verified","new":not bool(old and old[0])})
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,KeyError,subprocess.SubprocessError) as e:
            with db:db.execute("INSERT OR REPLACE INTO webapp_editions VALUES(?,NULL,?,?,?)",(edition,attempts,time.time()+min(3600,60*2**attempts),type(e).__name__))
            results.append({"sku":edition,"status":"deferred","error":type(e).__name__})
    verified=0
    verified_analysis=0
    for sku,digest in db.execute("SELECT sku,digest FROM webapp_editions WHERE digest IS NOT NULL"):
        path=out/(sku+".zip")
        is_analysis=sku.endswith("-ANALYSIS-V1")
        base=sku.removesuffix("-ANALYSIS-V1" if is_analysis else "-WEBAPP-V1")
        if base not in build_utilities.PROGRAMS or (is_analysis and base not in grouped):continue
        if path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:
            verified+=1
            verified_analysis+=int(is_analysis)
    return {"status":"completed","new":sum(x.get("new",False) for x in results),"verified_editions":verified,"verified_analysis_editions":verified_analysis,"items":results,"commercially_qualified":0}


ANALYSIS_JS="\"use strict\";\nconst $=id=>document.getElementById(id);\nlet generation=0,result=\"\",mode=\"\";\nfunction status(s){$(\"status\").textContent=s;}\nfunction reset(){generation++;result=\"\";mode=\"\";$(\"result\").value=\"\";$(\"download\").disabled=true;return generation;}\n$(\"data\").addEventListener(\"input\",()=>{reset();status(\"Données modifiées.\");});\n$(\"file\").addEventListener(\"change\",async()=>{const job=reset();const f=$(\"file\").files[0];if(!f)return;if(f.size>262144){status(\"Fichier trop volumineux.\");return;}try{const data=await f.text();if(job!==generation)return;$(\"data\").value=data;status(\"Fichier chargé.\");}catch{if(job===generation)status(\"Lecture impossible.\");}});\n$(\"sample\").addEventListener(\"click\",async()=>{const job=reset();try{const r=await fetch(\"/example\");if(!r.ok)throw Error();const data=await r.text();if(job!==generation)return;$(\"data\").value=data;status(\"Exemple chargé.\");}catch{if(job===generation)status(\"Exemple indisponible.\");}});\nasync function execute(path,label){const job=reset();status(\"Traitement en cours…\");try{const r=await fetch(path,{method:\"POST\",headers:{\"Content-Type\":\"text/plain;charset=UTF-8\",\"X-Local-Token\":document.querySelector('meta[name=\"local-token\"]').content},body:$(\"data\").value});if(!r.ok){const e=await r.json();throw Error(e.error||\"Traitement refusé\");}const data=await r.text();if(job!==generation)return;result=data;mode=label;$(\"result\").value=result;$(\"download\").disabled=false;status(label+\" — traitement terminé.\");}catch(e){if(job===generation)status(e.message||\"Traitement impossible.\");}}\n$(\"run\").addEventListener(\"click\",()=>execute(\"/run\",\"synthese\"));\n$(\"detail\").addEventListener(\"click\",()=>execute(\"/detail\",\"detail\"));\n$(\"download\").addEventListener(\"click\",()=>{if(!result)return;const url=URL.createObjectURL(new Blob([result],{type:\"text/csv;charset=utf-8\"}));const a=document.createElement(\"a\");a.href=url;a.download=\"flux-\"+mode+\".csv\";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});\n"

def analysis_members(sku,spec,contract):
    """Two consistent views of a certified grouped calculation. V1 ZIPs unchanged."""
    import build_utilities
    from titan_intelligence import compile_group_formula,GROUP_LABELS
    if contract.get("kind")!="group_formula" or compile_group_formula(contract)!=spec:
        raise ValueError("unrecognized analysis definition")
    h,c,fixture,expected,body=spec
    marker='    groups.setdefault(group,[]).append(value)\n'
    if body.count(marker)!=1:raise ValueError("incompatible trusted grouped compiler")
    detail=body.split(marker,1)[0]+'    out.append([group,record,value])\n'
    members=webapp_members(sku,spec)
    members["detail.py"]=build_utilities.source(h,"group_id,record_id,result",detail).encode("utf8")
    server=WEBAPP_SERVER.replace('if self.path!="/run":','if self.path not in ("/run","/detail"):')
    server=server.replace('str(ROOT/"app.py")','str(ROOT/("detail.py" if self.path=="/detail" else "app.py"))')
    if server==WEBAPP_SERVER or 'self.path=="/detail"' not in server:raise ValueError("incompatible trusted server")
    members["server.py"]=server.encode("utf8")
    page=members["index.html"].decode("utf8").replace("Exécuter le traitement","Calculer la synthèse")
    page=page.replace('id="run">Calculer la synthèse</button>','id="run">Calculer la synthèse</button><button id="detail">Voir les détails par enregistrement</button>')
    page=page.replace("Colonnes : <code>group_id,count,result</code>","Synthèse : <code>group_id,count,result</code>. Détail : <code>group_id,record_id,result</code>.")
    page=page.replace("Importer les données, exécuter le traitement et récupérer le résultat CSV.","Calculer le résultat de chaque enregistrement et le consolider par groupe ("+GROUP_LABELS[contract["reduction"]]+"). Exporter les deux vues séparément.")
    page=page.replace("Vérifiez le résultat avant usage métier.","Vérifiez le résultat avant usage métier. Les exports sont des CSV bruts : importer les identifiants en texte dans un tableur.")
    if 'id="detail"' not in page:raise ValueError("incompatible trusted interface")
    members["index.html"]=page.encode("utf8")
    members["app.js"]=ANALYSIS_JS.encode("utf8")
    members["README.txt"]+=b"\nEdition analyse: charger un seul CSV, calculer la synthese ou le detail, exporter chaque vue. Les deux utilisent la meme definition certifiee. Les fichiers V1 originaux restent inchanges. Le test HTTP ne remplace pas une recette dans un navigateur."
    return members

def analysis_contracts(db):
    import titan_innovation
    titan_innovation.init(db)
    result={}
    for key,raw in db.execute("""SELECT id,contract FROM innovation_needs WHERE status='design_approved'
                                AND contract LIKE '%"kind":"group_formula"%' ORDER BY id"""):
        contract=json.loads(raw)
        if titan_innovation.capability_verified(db,key,contract):
            result["FLUX-PY-INNOV-"+key.upper()]=contract
    return result
