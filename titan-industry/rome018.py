import csv,json,re,sys,hashlib,zipfile,io,gzip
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
            codes=[v.strip() for v in obj.values() if isinstance(v,str) and CODE.fullmatch(v.strip())]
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
        def parse(raw,name):
            if raw.startswith(b'PK\x03\x04'):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    print('Archive members:',z.namelist()[:30])
                    for member in z.infolist():
                        if not member.is_dir() and member.filename.lower().endswith(('.csv','.json')):
                            parse(z.read(member),name+'/'+member.filename)
                return
            if raw.startswith(b'\x1f\x8b'):
                parse(gzip.decompress(raw),name);return
            if name.lower().endswith('.json'):
                collect(json.loads(raw),name);return
            for encoding in ('utf-8-sig','cp1252','latin-1'):
                try:s=raw.decode(encoding);break
                except UnicodeDecodeError:continue
            try:dialect=csv.Sniffer().sniff(s[:8192],delimiters=';,\\t|')
            except csv.Error:
                delimiter=max(';,\\t|',key=s.splitlines()[0].count)
                reader=csv.DictReader(io.StringIO(s),delimiter=delimiter)
            else:reader=csv.DictReader(io.StringIO(s),dialect=dialect)
            for row in reader:collect(row,name)
        parse(raw,p.name)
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
