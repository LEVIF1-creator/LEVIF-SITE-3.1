"""Public product metadata validator; commercial implementations stay private."""
import json, re, argparse
from pathlib import Path
def validate(rows):
    ids=set(); keys=set()
    for row in rows:
        for field in ("id","occupation_id","title","workflow_key","platform","status","price_eur"):
            if field not in row: raise ValueError("Missing "+field)
        key=(row["occupation_id"],row["workflow_key"],row["platform"])
        if row["id"] in ids or key in keys: raise ValueError("Duplicate "+row["id"])
        ids.add(row["id"]); keys.add(key)
        if row["platform"] not in ("python","make"): raise ValueError("Invalid platform")
        if row["price_eur"] not in (29,39,59): raise ValueError("Invalid price")
        if row["status"]=="accepted" and not all(row.get("evidence",{}).get(k) for k in ("functional_test","documentation","private_package","demo")): raise ValueError("Missing acceptance evidence")
    return len(ids)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("registry");a=p.parse_args()
    print(validate(json.loads(Path(a.registry).read_text(encoding="utf-8"))))
