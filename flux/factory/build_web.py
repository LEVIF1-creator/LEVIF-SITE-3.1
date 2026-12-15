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
