"""LEVIF Commerce: read-only audit of orders and inventory. Python 3.11+."""
import argparse, csv, json, sys
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone

def money(value):
    d=Decimal(str(value))
    if not d.is_finite() or d<0: raise ValueError("Invalid nonnegative amount")
    return d

def instant(value):
    d=datetime.fromisoformat(value.replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("Timezone required")
    return d

def audit(row, now):
    findings=[]
    kind=row["kind"]
    if kind=="order":
        if row["paid"]=="true" and row["prepared"]=="false" and instant(row["prepare_by"])<now:
            findings.append("D1438-01")
        total=money(row["items"])+money(row["shipping"])+money(row["tax"])-money(row["discount"])
        if total!=money(row["total"]): findings.append("D1438-02")
    elif kind=="stock":
        available=money(row["physical"])-money(row["reserved"])-money(row["allocated"])
        if available<money(row["published"]): findings.append("D1438-05")
        if available+money(row["confirmed_inbound"])<money(row["lead_demand"])+money(row["safety"]):
            findings.append("D1438-06")
    elif kind=="promotion":
        margin=money(row["revenue"])-money(row["discount"])-money(row["fees"])-money(row["direct_cost"])
        if margin<Decimal(row["minimum_margin"]): findings.append("D1438-09")
    else: raise ValueError("Unknown record kind")
    return findings

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv"); p.add_argument("--as-of",required=True)
    args=p.parse_args()
    now=instant(args.as_of)
    results=[]; errors=[]; seen=set()
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        for i,row in enumerate(csv.DictReader(f),2):
            try:
                key=row["id"]
                if not key or key in seen: raise ValueError("Missing or duplicate id")
                seen.add(key)
                results.append({"id":key,"findings":audit(row,now)})
            except (ValueError,KeyError,TypeError,InvalidOperation):
                errors.append({"line":i,"error":"Invalid or incomplete record"})
    print(json.dumps({"as_of":now.isoformat(),"results":results,"errors":errors},ensure_ascii=False))
    return 2 if errors else 0
if __name__=="__main__": sys.exit(main())
