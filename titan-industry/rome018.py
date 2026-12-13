import csv,json,re,sys,hashlib
from pathlib import Path
from engine import normalize
CODE=re.compile(r'^[A-Z][0-9]{4}$')
STOP={'de','du','des','la','le','les','et','en','a','d','l','technicien','technicienne','specialiste'}
def tokens(s):return set(normalize(s).split())-STOP
def run(src,out):
    src=Path(src);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    records=set()
    def collect(obj,origin,code=None):
        if isinstance(obj,dict):
            codes=[str(v) for v in obj.values() if isinstance(v,str) and CODE.fullmatch(v)]
            code=codes[0] if codes else code
            if code:
                for k,v in obj.items():
                    if isinstance(v,str) and re.search('libell|appellation|intitule|label|titre',normalize(k)) and 3<len(v)<180:
                        records.add((code,v,origin))
            for v in obj.values():
                if isinstance(v,(dict,list)):collect(v,origin,code)
        elif isinstance(obj,list):
            for v in obj:collect(v,origin,code)
    for p in (src/'rome-11.csv',src/'rome-12.json'):
        raw=p.read_bytes()
        print(p.name,len(raw),hashlib.sha256(raw).hexdigest())
        if p.suffix=='.json':collect(json.loads(raw),p.name)
        else:
            s=raw.decode('utf-8-sig',errors='replace')
            try:
                dialect=csv.Sniffer().sniff(s[:8192],delimiters=';,\t|')
                reader=csv.DictReader(s.splitlines(),dialect=dialect)
            except csv.Error:
                header=s.splitlines()[0]
                delimiter=max(';,\t|',key=header.count)
                print('CSV fallback delimiter:',repr(delimiter),'header:',header[:500])
                reader=csv.DictReader(s.splitlines(),delimiter=delimiter)
            for row in reader:collect(row,p.name)
    print('ROME code-label evidence:',len(records))
    report=[]
    for row in json.loads((src/'esco-review.json').read_text()):
        a=tokens(row['label']);hits=[]
        for code,label,origin in records:
            b=tokens(label);score=len(a&b)/max(1,len(a|b))
            if score>=.25:hits.append({'code':code,'label':label,'source':origin,'score':score})
        hits.sort(key=lambda x:(-x['score'],x['code'],x['label']))
        report.append({'candidate':row['label'],'rome':hits[:10],'esco':row.get('hits',[]),'status':'manual_semantic_review' if hits else 'insufficient_rome_evidence'})
    (out/'rome-esco-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Candidates:',len(report),'with ROME evidence:',sum(bool(r['rome']) for r in report))
if __name__=='__main__':run(*sys.argv[1:])
