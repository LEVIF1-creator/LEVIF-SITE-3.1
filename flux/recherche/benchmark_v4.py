"""Isolated benchmark; reports measured latency, never publishes fixtures."""
import tempfile,pathlib,sqlite3,time,json,argparse,statistics
from load_v3 import build,synthetic
from server_v3 import search
def run(n):
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/'benchmark.db'; t=time.perf_counter(); build(p,synthetic(n)); elapsed=time.perf_counter()-t
        with sqlite3.connect(p) as db:
            count=db.execute('SELECT count(*) FROM products').fetchone()[0]; assert count==n
            times=[]
            for i in range(20):
                t=time.perf_counter(); a=search(db,{'q':['stock'],'tech':['Python'],'occupation':[f'M{2*i+1:05}'],'limit':['24']}); times.append(time.perf_counter()-t)
                assert a['items'] and all(x['tech']=='Python' for x in a['items'])
            a=search(db,{'limit':['24']}); b=search(db,{'limit':['24'],'after':[a['next']]}); assert not {x['id'] for x in a['items']} & {x['id'] for x in b['items']}
        return dict(rows=count,build_seconds=elapsed,median_query_ms=statistics.median(times)*1000,max_query_ms=max(times)*1000,bytes=p.stat().st_size)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--sizes',nargs='+',type=int,default=[100000,500000,1000000,3500000]); a=p.parse_args()
    for n in a.sizes: print(json.dumps(run(n)),flush=True)
