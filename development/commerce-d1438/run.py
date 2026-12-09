"""FLUX commerce CLI: JSON input, atomic report, no external writes."""
import argparse,json,os,tempfile
from pathlib import Path
from rules import evaluate
def main():
    p=argparse.ArgumentParser(description="LEVIF PRODUCTION — FLUX Commerce")
    p.add_argument("--rule",type=int,choices=range(1,21),required=True)
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if a.input.resolve()==a.output.resolve():p.error("Input and output must differ")
    if a.output.exists():p.error("Output already exists")
    records=json.loads(a.input.read_text(encoding="utf-8"))
    if not isinstance(records,list):p.error("Expected JSON array")
    results=[]; seen=set()
    for i,r in enumerate(records):
        try:
            if not isinstance(r,dict):raise ValueError("Expected object")
            key=r["id"]
            if not isinstance(key,str) or not key or key in seen:raise ValueError("Invalid or duplicate ID")
            seen.add(key)
            flag=evaluate(a.rule,r)
            if not isinstance(flag,bool):raise ValueError("Invalid result")
            results.append({"id":key,"status":"alert" if flag else "ok"})
        except (ValueError,TypeError,KeyError,ArithmeticError) as e:
            results.append({"row":i+1,"status":"error","error_type":type(e).__name__})
    report={"product":f"FLUX-D1438-{a.rule:02}","results":results}
    with a.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    return 2 if any(r["status"]=="error" for r in results) else 0
if __name__=="__main__":raise SystemExit(main())
