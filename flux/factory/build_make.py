"""Discover existing Make blueprints; package only parseable candidates, never run Make."""
import json, hashlib, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def validate_blueprint(obj):
    """Offline structural checks, not a guarantee of Make importability."""
    if not isinstance(obj,dict): raise ValueError("invalid blueprint")
    ids=set()
    def walk(flow,depth=0):
        if depth>32 or not isinstance(flow,list) or not flow:
            raise ValueError("invalid flow")
        for m in flow:
            if not isinstance(m,dict): raise ValueError("invalid module")
            ident=m.get("id")
            if type(ident) is not int or ident<1 or ident in ids:
                raise ValueError("invalid or duplicate module id")
            ids.add(ident)
            if not isinstance(m.get("module"),str) or not m["module"].strip():
                raise ValueError("missing module name")
            if "routes" in m:
                if not isinstance(m["routes"],list) or not m["routes"]:
                    raise ValueError("invalid routes")
                for route in m["routes"]:
                    if not isinstance(route,dict): raise ValueError("invalid route")
                    walk(route.get("flow"),depth+1)
            if "onerror" in m: walk(m["onerror"],depth+1)
    walk(obj.get("flow"))
    return len(ids)

def build(output):
    output.mkdir(parents=True,exist_ok=True)
    reports=[];seen=set()
    # Offline workflow specifications: deliberately not advertised as import-verified blueprints.
    workflows=[
        ("STOCK-ALERT","sku,stock,minimum","stock < minimum","Notify purchasing with SKU and shortage"),
        ("INVOICE-REMINDER","invoice,due_date,paid","paid = false and due_date < today","Send reminder to approved recipient"),
        ("APPOINTMENT-REMINDER","appointment,start,consent","consent = true and start within 24 hours","Send appointment reminder"),
        ("QUALITY-ALERT","batch,inspected,defective,limit","inspected > 0 and defective / inspected > limit","Create quality review ticket"),
        ("BUDGET-ALERT","category,budget,actual","actual > budget","Notify budget owner"),
        ("EXPIRY-ALERT","item,expiry,warning_days","expiry <= today + warning_days","Notify inventory owner"),
    ]
    for name,fields,condition,action in workflows:
        sku="FLUX-MAKE-"+name+"-DESIGN-001"
        spec={"sku":sku,"input_fields":fields.split(","),"steps":[{"type":"scheduled_trigger"},{"type":"read_records"},{"type":"validate_fields"},{"type":"filter","condition":condition},{"type":"deduplicate","key":"record identifier + event date"},{"type":"action","description":action},{"type":"log_outcome"}],"error_policy":"log failed record; retry only transient errors; never resend confirmed actions","status":"design_only_not_importable"}
        dest=output/(sku+".zip")
        with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("workflow-spec.json",json.dumps(spec,indent=2))
            z.writestr("README.txt","LEVIF FLUX — workflow design only. Not a Make blueprint. Configure trigger, source, filter, destination, credentials and error handler in Make. Import and execution are not validated. Not for sale.")
        reports.append({"sku":sku,"status":"design_only_not_importable"})
    for p in sorted((ROOT/"flux").rglob("*.json")):
        if "blueprint" not in p.name.lower():continue
        try:
            obj=json.loads(p.read_text(encoding="utf-8-sig"))
            modules=validate_blueprint(obj)
            raw=json.dumps(obj,sort_keys=True,ensure_ascii=False).encode("utf8")
            digest=hashlib.sha256(raw).hexdigest()
            if digest in seen:continue
            seen.add(digest)
            sku="MAKE-"+digest[:20]
            dest=output/(sku+".zip");tmp=dest.with_suffix(".tmp")
            with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
                z.writestr("blueprint.json",raw)
                z.writestr("README.txt","LEVIF FLUX — candidat Make. Importer le blueprint dans un scenario de test, configurer les connexions et verifier chaque module. Import et execution non verifies. Ne pas activer en production sans validation.")
            with zipfile.ZipFile(tmp) as z:
                if z.testzip():raise ValueError("CRC")
            tmp.replace(dest)
            reports.append({"sku":sku,"source":str(p.relative_to(ROOT)),"status":"structure_checked_only","modules":modules})
        except (ValueError,OSError) as e:
            reports.append({"source":str(p.relative_to(ROOT)),"status":"rejected","error":str(e)})
    # Build a portable, connection-free JSON parsing scenario candidate.
    # Module identifiers follow Make export conventions; import still requires verification.
    for name,fields,condition,action in workflows:
        sku="FLUX-MAKE-"+name+"-JSON-INGEST-V1"
        sample={field:"example" for field in fields.split(",")}
        blueprint={"name":"LEVIF FLUX "+name+" JSON intake","flow":[{"id":1,"module":"json:ParseJSON","version":1,"parameters":{"type":""},"mapper":{"json":json.dumps(sample)},"metadata":{"designer":{"x":0,"y":0}}}],"metadata":{"version":1,"scenario":{"roundtrips":1,"maxErrors":3,"autoCommit":True,"sequential":True},"designer":{"orphans":[]}}}
        with zipfile.ZipFile(output/(sku+".zip"),"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("blueprint.json",json.dumps(blueprint,ensure_ascii=False,indent=2))
            z.writestr("example.json",json.dumps(sample,indent=2))
            z.writestr("README.txt","LEVIF FLUX — JSON intake candidate. Import not verified. Configure JSON data structure and replace sample with mapped input. Intended downstream condition: "+condition+". Intended action: "+action+". Neither condition nor action is implemented in this starter. Not for sale.")
        reports.append({"sku":sku,"status":"partial_blueprint_import_unverified"})
    (output/"make-report.json").write_text(json.dumps(reports,indent=2),encoding="utf8")
    return reports


# Pure, connection-free threshold scenarios. These are editions of existing
# functions, not additional independent business functions or Make live tests.
RULE_SYMBOLS={"gt":">","lt":"<","ge":">=","le":"<=","eq":"="}
def rule_blueprint(contract,identifier="T1",actual=1,threshold=0):
    from titan_intelligence import compile_rule
    compile_rule(contract)
    if type(actual) is not int or type(threshold) is not int or min(actual,threshold)<0 or max(actual,threshold)>10**12:
        raise ValueError("invalid numeric fixture")
    if not isinstance(identifier,str) or not identifier.isalnum() or len(identifier)>40:raise ValueError("invalid fixture identifier")
    def module(ident,variables):
        return {"id":ident,"module":"util:SetVariables","version":1,"parameters":{},
            "mapper":{"variables":[{"name":k,"value":v} for k,v in variables]},
            "metadata":{"designer":{"x":300*(ident-1),"y":0}}}
    # Explicitly map the outputs of the first module. The condition is a closed
    # grammar, never copied from a local model or evaluated with Python eval.
    symbol=RULE_SYMBOLS[contract["operator"]]
    return {"name":"LEVIF FLUX - numeric threshold","flow":[
        module(1,[("record_id",identifier),("actual",actual),("threshold",threshold)]),
        module(2,[("record_id","{{1.record_id}}"),("observed","{{1.actual}}"),("threshold","{{1.threshold}}"),
            ("matched","{{if(1.actual "+symbol+" 1.threshold; yes; no)}}")])],
        "metadata":{"version":1,"scenario":{"roundtrips":1,"maxErrors":3,"autoCommit":True,"sequential":True},"designer":{"orphans":[]}}}

def simulate_rule_blueprint(blueprint):
    """Independent interpreter for this tiny subset, not the Make runtime."""
    import re,operator
    if validate_blueprint(blueprint)!=2:raise ValueError("unexpected module count")
    flow=blueprint["flow"]
    if [m["id"] for m in flow]!=[1,2] or any(m["module"]!="util:SetVariables" or m["version"]!=1 or m.get("parameters")!={} or set(m["mapper"])!={"variables"} for m in flow):
        raise ValueError("unexpected module")
    first,second=[{v["name"]:v["value"] for v in m["mapper"]["variables"]} for m in flow]
    if set(first)!={"record_id","actual","threshold"} or len(flow[0]["mapper"]["variables"])!=3 or set(second)!={"record_id","observed","threshold","matched"} or len(flow[1]["mapper"]["variables"])!=4:
        raise ValueError("unexpected variables")
    if any(type(first[k]) is not int or not 0<=first[k]<=10**12 for k in ("actual","threshold")):raise ValueError("invalid numeric values")
    ops={">":operator.gt,"<":operator.lt,">=":operator.ge,"<=":operator.le,"=":operator.eq}
    match=re.fullmatch(r"\{\{if\(1\.actual (>=|<=|>|<|=) 1\.threshold; yes; no\)\}\}",second["matched"])
    if not match or second["record_id"]!="{{1.record_id}}" or second["observed"]!="{{1.actual}}" or second["threshold"]!="{{1.threshold}}":
        raise ValueError("unexpected expression")
    return [first["record_id"],str(first["actual"]),str(first["threshold"]),"yes" if ops[match[1]](first["actual"],first["threshold"]) else "no"]

def rule_edition_members(base,contract):
    from titan_intelligence import compile_rule
    import csv,io
    spec=compile_rule(contract)
    fields=spec[0].split(",")
    cases=list(csv.reader(io.StringIO(spec[2])))
    wanted={tuple(r) for r in spec[3]}
    results=[]
    for identifier,a,b in cases:
        blueprint=rule_blueprint(contract,identifier,int(a),int(b))
        observed=simulate_rule_blueprint(blueprint)
        expected=[identifier,a,b,"yes" if (identifier,a,b) in wanted else "no"]
        if observed!=expected:raise ValueError("offline rule mismatch")
        results.append({"input":[identifier,int(a),int(b)],"expected":expected})
    initial=rule_blueprint(contract,cases[1][0],int(cases[1][1]),int(cases[1][2]))
    files={
        "blueprint.json":json.dumps(initial,ensure_ascii=False,indent=2),
        "test-cases.json":json.dumps({"schema":1,"columns":fields,"cases":results,"make_import_verified":False,"make_execution_verified":False},indent=2),
        "README.txt":"LEVIF FLUX — candidat Make de "+base+"\nDeux modules Tools / Set variables. Le premier reçoit un identifiant et deux entiers positifs ou nuls (maximum 10^12); le second renvoie record_id, observed, threshold et matched (yes/no). Champs métier : "+", ".join(fields)+". Importer dans un scénario isolé, vérifier le mappage et les six cas fournis, puis remplacer les valeurs de démonstration par la source autorisée. Aucune connexion externe, action d'envoi ou planification intégrée. Import et exécution Make non vérifiés; simulation locale uniquement. Pas de vente ni d'activation avant recette."
    }
    return {k:v.encode("utf8") for k,v in files.items()}

def verify_rule_edition(path,base,contract):
    expected=rule_edition_members(base,contract)
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist())!=sorted(expected) or any(z.read(k)!=v for k,v in expected.items()):raise ValueError("unrecognized Make edition")
        simulate_rule_blueprint(json.loads(z.read("blueprint.json")))
    return ["exact_blueprint","closed_modules","six_offline_cases","no_connections"]

def approved_rules(db):
    import build_utilities,titan_innovation
    titan_innovation.init(db)
    candidates=dict(build_utilities.RULE_CONTRACTS)
    for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved'"):
        spec=json.loads(raw)
        if spec.get("kind")=="rule":candidates["FLUX-PY-INNOV-"+key.upper()]={k:spec[k] for k in titan_innovation.FIELDS["rule"]}
    return candidates

def produce_rule_editions(db,state,inspect,privacy_gate,limit=5):
    import os,time,tempfile,shutil,re,build_utilities,titan_queue
    from titan_intelligence import compile_rule
    state=Path(state)
    out=state/"output"/"make-editions"
    out.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(state).free<2*1024**3:return {"status":"low_disk","new":0}
    titan_queue.init(db)
    db.execute("""CREATE TABLE IF NOT EXISTS make_editions(
        sku TEXT PRIMARY KEY,digest TEXT,attempts INTEGER NOT NULL DEFAULT 0,
        retry_after REAL NOT NULL DEFAULT 0,error TEXT)""")
    db.commit()
    built={r[0] for r in db.execute("SELECT artifact_sha256 FROM titan_tasks WHERE state='built'")}
    results=[]
    for base,contract in sorted(approved_rules(db).items()):
        if len(results)>=max(1,min(10,limit)):break
        if not re.fullmatch(r"FLUX-PY-[A-Z0-9-]{1,140}",base):continue
        sku=base+"-MAKE-V1";dest=out/(sku+".zip")
        old=db.execute("SELECT digest,attempts,retry_after FROM make_editions WHERE sku=?",(sku,)).fetchone()
        if old and old[0] and dest.is_file() and not dest.is_symlink() and hashlib.sha256(dest.read_bytes()).hexdigest()==old[0]:continue
        if old and (old[1]>=5 or old[2]>time.time()):continue
        source=state/"output"/"utilities"/(base+".zip")
        if not source.is_file() or source.is_symlink():continue
        if hashlib.sha256(source.read_bytes()).hexdigest() not in built:continue
        attempts=(old[1] if old else 0)+1
        try:
            inspect(source)
            h,c,f,e,b=compile_rule(contract)
            with zipfile.ZipFile(source) as z:
                privacy_gate(z)
                if z.read("app.py")!=build_utilities.source(h,c,b).encode("utf8") or z.read("example.csv")!=(h+"\n"+f).encode("utf8"):raise ValueError("base archive mismatch")
            with tempfile.TemporaryDirectory(dir=out) as d:
                staged=Path(d)/dest.name
                with zipfile.ZipFile(staged,"w",zipfile.ZIP_DEFLATED) as z:
                    for name,content in rule_edition_members(base,contract).items():z.writestr(name,content)
                inspect(staged)
                with zipfile.ZipFile(staged) as z:privacy_gate(z)
                verify_rule_edition(staged,base,contract)
                if dest.is_symlink():raise ValueError("unsafe destination")
                if not dest.exists():
                    try:os.link(staged,dest)
                    except FileExistsError:pass
                if dest.is_symlink():raise ValueError("unsafe destination")
                verify_rule_edition(dest,base,contract)
                digest=hashlib.sha256(dest.read_bytes()).hexdigest()
            with db:db.execute("INSERT OR REPLACE INTO make_editions VALUES(?,?,0,0,NULL)",(sku,digest))
            results.append({"sku":sku,"status":"offline_verified_make_review_required","new":not bool(old and old[0])})
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,KeyError) as e:
            with db:db.execute("INSERT OR REPLACE INTO make_editions VALUES(?,NULL,?,?,?)",(sku,attempts,time.time()+min(3600,60*2**attempts),type(e).__name__))
            results.append({"sku":sku,"status":"deferred","error":type(e).__name__})
    verified=0
    for sku,digest in db.execute("SELECT sku,digest FROM make_editions WHERE digest IS NOT NULL"):
        path=out/(sku+".zip")
        if path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:verified+=1
    return {"status":"completed","new":sum(x.get("new",False) for x in results),"verified_editions":verified,"items":results,"make_import_verified":False,"commercially_qualified":0}
