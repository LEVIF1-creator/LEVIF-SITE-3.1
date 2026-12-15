"""Distinct offline business utilities, with executable acceptance fixtures."""
import csv, io, json, zipfile, subprocess, sys, tempfile
from pathlib import Path
PROGRAMS = {
"FLUX-PY-STOCK-REORDER-001": ("sku,stock,minimum,target", "sku,quantity", "A,2,5,12\nB,8,5,12\n", [["A","10"]], """
for r in rows:
    stock,minimum,target=(integer(r[k]) for k in ("stock","minimum","target"))
    if target<minimum: raise ValueError("target below minimum")
    if stock<minimum: out.append([r["sku"],target-stock])
"""),
"FLUX-PY-INVOICE-DUPLICATES-001": ("supplier,invoice,amount_cents", "supplier,invoice,occurrences", "X,F1,100\nX,F1,100\nY,F1,200\n", [["X","F1","2"]], """
counts={}
for r in rows:
    integer(r["amount_cents"])
    key=(r["supplier"].strip().casefold(),r["invoice"].strip().casefold())
    if not all(key): raise ValueError("empty identifier")
    if key not in counts: counts[key]=[r["supplier"],r["invoice"],0]
    counts[key][2]+=1
out.extend(v for v in counts.values() if v[2]>1)
"""),
"FLUX-PY-CAPACITY-001": ("employee,date,minutes,capacity", "employee,date,excess_minutes", "A,2026-12-15,300,480\nA,2026-12-15,240,480\n", [["A","2026-12-15","60"]], """
from datetime import date
groups={}
for r in rows:
    date.fromisoformat(r["date"])
    key=(r["employee"],r["date"])
    minutes,capacity=integer(r["minutes"]),integer(r["capacity"])
    total,old=groups.get(key,(0,capacity))
    if old!=capacity: raise ValueError("inconsistent capacity")
    groups[key]=(total+minutes,capacity)
out.extend([*k,total-cap] for k,(total,cap) in groups.items() if total>cap)
"""),
"FLUX-PY-MARGIN-001": ("sku,price_cents,cost_cents,quantity", "sku,margin_cents", "A,150,100,3\nB,80,100,2\n", [["A","150"],["B","-40"]], """
for r in rows:
    price,cost,qty=(integer(r[k]) for k in ("price_cents","cost_cents","quantity"))
    out.append([r["sku"],(price-cost)*qty])
"""),
"FLUX-PY-DELIVERY-LATE-001": ("order,due,delivered", "order,days_late", "A,2026-12-01,2026-12-04\nB,2026-12-04,2026-12-03\n", [["A","3"]], """
from datetime import date
for r in rows:
    days=(date.fromisoformat(r["delivered"])-date.fromisoformat(r["due"])).days
    if days>0: out.append([r["order"],days])
"""),
"FLUX-PY-QUALITY-001": ("batch,inspected,defective,limit_bps", "batch,defect_bps", "A,100,5,300\nB,100,1,300\n", [["A","500"]], """
for r in rows:
    n,d,limit=(integer(r[k]) for k in ("inspected","defective","limit_bps"))
    if not n or d>n or limit>10000: raise ValueError("invalid inspection")
    if d*10000>limit*n: out.append([r["batch"],(d*10000+n-1)//n])
"""),
}
def source(header, output, body):
    return """import csv,sys
from pathlib import Path
def integer(s):
    n=int(s)
    if n<0: raise ValueError("negative input")
    return n
def main():
    if len(sys.argv)!=3: raise SystemExit("Usage: python app.py input.csv output.csv")
    src,dst=map(Path,sys.argv[1:])
    if src.resolve()==dst.resolve(): raise ValueError("input and output must differ")
    with src.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=HEADER: raise ValueError("invalid CSV columns")
        rows=list(reader)
    out=[]
""" .replace("HEADER",repr(header.split(","))) + "".join("    "+line+"\n" for line in body.strip().splitlines()) + """
    with dst.open("x",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(OUTPUT);w.writerows(out)
if __name__=="__main__": main()
""".replace("OUTPUT",repr(output.split(",")))
def build(output):
    output.mkdir(parents=True,exist_ok=True)
    reports=[]
    for sku,(header,columns,fixture,expected,body) in PROGRAMS.items():
        code=source(header,columns,body)
        example=header+"\n"+fixture
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/"app.py").write_text(code,encoding="utf8")
            (p/"input.csv").write_text(example,encoding="utf8")
            cmd=[sys.executable,str(p/"app.py"),str(p/"input.csv"),str(p/"out.csv")]
            subprocess.run(cmd,check=True,timeout=20,capture_output=True)
            with (p/"out.csv").open(newline="",encoding="utf8") as f:
                assert list(csv.reader(f))==[columns.split(",")]+expected
            assert subprocess.run(cmd,timeout=20,capture_output=True).returncode!=0
            (p/"input.csv").write_text("invalid\n1\n",encoding="utf8")
            assert subprocess.run(cmd[:-1]+[str(p/"bad.csv")],timeout=20,capture_output=True).returncode!=0
            assert not (p/"bad.csv").exists()
        with zipfile.ZipFile(output/(sku+".zip"),"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("app.py",code)
            z.writestr("example.csv",example)
            z.writestr("README.txt",sku+" — LEVIF FLUX\nPython 3.12, standard library only.\nRun: python app.py example.csv result.csv\nCSV columns: "+header+"\nOutput: "+columns+"\nUse a new output filename. Fixture-tested candidate; business validation pending.")
            z.writestr("START.bat",'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 app.py example.csv result.csv\r\npause\r\n')
        reports.append({"sku":sku,"tests":3,"status":"fixture_candidate"})
    return reports
