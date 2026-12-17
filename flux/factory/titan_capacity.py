"""Offline benchmark of real utility builds; no commercial qualification."""
import argparse,json,time,tempfile,statistics,os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from build_utilities import PROGRAMS,build_one

def task(item):
    sku,spec,root=item
    start=time.monotonic()
    try:
        with tempfile.TemporaryDirectory(dir=root) as d:
            result=build_one(Path(d),sku,spec)
            size=sum(p.stat().st_size for p in Path(d).glob("*.zip"))
            return {"ok":result.get("tests",0)>=6 and size>0,"seconds":time.monotonic()-start,"bytes":size}
    except Exception as e:
        return {"ok":False,"seconds":time.monotonic()-start,"error":type(e).__name__}

def benchmark(root,workers=2,limit=20):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    workers=max(1,min(workers,os.cpu_count() or 1,8))
    items=[(sku,spec,str(root)) for sku,spec in sorted(PROGRAMS.items())[:max(1,min(limit,100))]]
    start=time.monotonic()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results=list(pool.map(task,items))
    elapsed=max(.001,time.monotonic()-start)
    good=[r for r in results if r["ok"]]
    rate=len(good)/elapsed
    return {"workers":workers,"attempts":len(results),"passed":len(good),"failed":len(results)-len(good),"elapsed_seconds":elapsed,"products_per_hour_fixture_only":rate*3600,"median_build_seconds":statistics.median(r["seconds"] for r in good) if good else None,"projected_days_fixture_only":3500000/rate/86400 if rate else None,"projected_archive_bytes":int(statistics.mean(r["bytes"] for r in good)*3500000) if good else None,"commercial_throughput_verified":False,"errors":[r.get("error","acceptance_failed") for r in results if not r["ok"]]}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--workers",type=int,default=2);p.add_argument("--limit",type=int,default=20)
    a=p.parse_args();print(json.dumps(benchmark(a.root,a.workers,a.limit)))
