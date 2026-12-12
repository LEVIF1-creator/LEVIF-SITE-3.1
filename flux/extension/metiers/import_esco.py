"""Import official ESCO French CSV; no fabricated codes or automatic approval."""
import csv, json, hashlib, unicodedata, re, argparse
from pathlib import Path
def norm(s):
    return re.sub(r"[^a-z0-9]+"," ",unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()).strip()
def build(source, historical):
    old={norm(row[1]) for lot in historical for row in lot}
    seen=set(); labels=set(); result=[]
    with open(source,encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            uri=row.get("conceptUri","").strip(); label=row.get("preferredLabel","").strip()
            if not uri or not label or uri in seen or norm(label) in labels: continue
            if not uri.startswith("http://data.europa.eu/esco/occupation/"): continue
            seen.add(uri); labels.add(norm(label))
            aliases=[x.strip() for x in row.get("altLabels","").splitlines() if x.strip()]
            overlap=bool(old & {norm(x) for x in [label,*aliases]})
            result.append({"id":"FLX-EXT-OCC-"+hashlib.sha256(uri.encode()).hexdigest()[:24],"label":label,"aliases":aliases,"esco_uri":uri,"isco":row.get("iscoGroup",""),"description":row.get("description",""),"historical_label_overlap":overlap,"status":"review_required","source":"ESCO French CSV"})
    return sorted(result,key=lambda x:x["id"])
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("csv"); p.add_argument("historical"); p.add_argument("output"); a=p.parse_args()
    rows=build(a.csv,json.loads(Path(a.historical).read_text(encoding="utf-8")))
    with open(a.output,"x",encoding="utf-8") as f: json.dump(rows,f,ensure_ascii=False,indent=2)
    print(json.dumps({"candidates":len(rows),"historical_label_overlap":sum(x["historical_label_overlap"] for x in rows),"validated":0}))
