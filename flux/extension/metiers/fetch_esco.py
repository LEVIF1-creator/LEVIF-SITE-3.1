"""Fetch ESCO occupation search pages into a resumable local CSV."""
import csv, json, time, urllib.request, urllib.parse, argparse
from pathlib import Path
def run(out):
    out=Path(out); checkpoint=out.with_suffix(".checkpoint.json")
    state=json.loads(checkpoint.read_text()) if checkpoint.exists() else {"offset":0,"rows":{}}
    while True:
        params=urllib.parse.urlencode({"type":"occupation","language":"fr","limit":100,"offset":state["offset"],"full":"true"})
        req=urllib.request.Request("https://ec.europa.eu/esco/api/search?"+params,headers={"Accept":"application/json","User-Agent":"FLUX occupation research"})
        with urllib.request.urlopen(req,timeout=60) as response: data=json.load(response)
        rows=data.get("_embedded",{}).get("results",[])
        if not rows: break
        before=len(state["rows"])
        for row in rows:
            uri=row.get("uri",""); label=row.get("title","")
            if uri and label: state["rows"][uri]={"conceptUri":uri,"preferredLabel":label,"description":row.get("description","") if isinstance(row.get("description"),str) else ""}
        if len(state["rows"])==before: raise RuntimeError("Pagination did not advance")
        state["offset"]+=len(rows)
        tmp=checkpoint.with_suffix(".tmp"); tmp.write_text(json.dumps(state,ensure_ascii=False),encoding="utf-8"); tmp.replace(checkpoint)
        time.sleep(1)
    with out.open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=["conceptUri","preferredLabel","description"]); writer.writeheader(); writer.writerows(state["rows"].values())
    print(len(state["rows"]))
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("output"); run(p.parse_args().output)
