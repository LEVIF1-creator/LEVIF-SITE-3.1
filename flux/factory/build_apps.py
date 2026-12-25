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
        if sorted(z.namelist())!=sorted(expected) or any(z.read(n)!=data for n,data in expected.items()):
            raise ValueError("web edition differs from trusted generator")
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
    if analysis_contract is not None:checks.extend(["independent_detail_output","detail_invalid_input_rejected","detail_token_required","detail_origin_restricted","detail_source_not_exposed"])
    return checks

def produce_webapps(db,state,inspect,privacy_gate,limit=5):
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
    results=[]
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
        if old and old[0] and dest.is_file() and not dest.is_symlink() and hashlib.sha256(dest.read_bytes()).hexdigest()==old[0]:continue
        if old and (old[1]>=5 or old[2]>time.time()):continue
        source=state/"output"/"utilities"/(sku+".zip")
        if not source.is_file() or source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() not in built:continue
        attempts=(old[1] if old else 0)+1
        try:
            inspect(source)
            members=analysis_members(sku,spec,contract) if contract is not None else webapp_members(sku,spec)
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
