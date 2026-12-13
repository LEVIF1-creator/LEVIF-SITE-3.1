import json,urllib.request,urllib.parse,time,hashlib
from pathlib import Path
from engine import normalize
ROOT=Path(__file__).resolve().parent
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'FLUX-TITAN/1.0'}),timeout=45) as r:return r.read()
def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    metadata=json.loads(get('https://www.data.gouv.fr/api/1/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome/'))
    resources=metadata['resources']
    (out/'rome-metadata.json').write_text(json.dumps(metadata,ensure_ascii=False))
    for i,r in enumerate(resources):
        if r.get('format','').lower() in ('zip','csv','xlsx','json') and r.get('url'):
            raw=get(r['url'])
            (out/('rome-'+str(i)+'.'+r['format'].lower())).write_bytes(raw)
            print('ROME',i,r.get('title'),len(raw),hashlib.sha256(raw).hexdigest())
    jobs=json.loads((ROOT/'candidates-005.json').read_text())['jobs']
    results=[]
    for label in jobs:
        url='https://ec.europa.eu/esco/api/search?'+urllib.parse.urlencode({'text':label,'type':'occupation','language':'fr','limit':10,'selectedVersion':'v1.2.0'})
        try:
            data=json.loads(get(url))
            hits=data.get('_embedded',{}).get('results',[])
            exact=[x for x in hits if normalize(x.get('title',''))==normalize(label) and x.get('uri')]
            results.append({'label':label,'url':url,'hits':hits,'status':'exact_source_match' if exact else 'manual_review'})
        except Exception as e:results.append({'label':label,'url':url,'status':'retrieval_error','error':str(e)})
        time.sleep(1)
        (out/'esco-review.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print('ESCO queries:',len(results),'exact:',sum(x['status']=='exact_source_match' for x in results),'errors:',sum(x['status']=='retrieval_error' for x in results))
if __name__=='__main__':
    import sys
    main(sys.argv[1])
