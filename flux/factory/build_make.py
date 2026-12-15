"""Discover existing Make blueprints; package only parseable candidates, never run Make."""
import json, hashlib, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def build(output):
    output.mkdir(parents=True,exist_ok=True)
    reports=[];seen=set()
    for p in sorted((ROOT/"flux").rglob("*.json")):
        if "blueprint" not in p.name.lower():continue
        try:
            obj=json.loads(p.read_text(encoding="utf-8-sig"))
            if not isinstance(obj,dict) or not isinstance(obj.get("flow"),list) or not obj["flow"]:continue
            if not all(isinstance(m,dict) and isinstance(m.get("module"),str) and "id" in m for m in obj["flow"]):continue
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
            reports.append({"sku":sku,"source":str(p.relative_to(ROOT)),"status":"structure_checked_only"})
        except (ValueError,OSError) as e:
            reports.append({"source":str(p.relative_to(ROOT)),"status":"rejected","error":str(e)})
    (output/"make-report.json").write_text(json.dumps(reports,indent=2),encoding="utf8")
    return reports
