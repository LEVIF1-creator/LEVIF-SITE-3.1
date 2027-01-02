import gzip,hashlib,json,pathlib,collections
R=pathlib.Path(__file__).resolve().parent;source=R/'rome63-activities.json';snapshot=json.loads(source.read_text());links=collections.defaultdict(list)
for occ,k,group,core in snapshot['links']:
 s=snapshot['skills'][str(k)];links[occ].append({'id':k,'group':group,'core':core,**s})
header={'schema':1,'provenance':snapshot['provenance'],'snapshot_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'counts':{'occupations':len(snapshot['occupations']),'links':len(snapshot['links']),'skills':len(snapshot['skills'])}}
out=R/'rome63-activities.jsonl.gz'
with out.open('wb') as f,gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=9) as gz:
 def add(x):gz.write((json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode())
 add(header)
 for code,occ in sorted(snapshot['occupations'].items()):add({'code':code,**occ,'activities':sorted(links[code],key=lambda x:x['id'])})
print(out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest(),header['counts'])
