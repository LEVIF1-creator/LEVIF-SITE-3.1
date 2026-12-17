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
