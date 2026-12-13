import csv,json,hashlib,argparse
from pathlib import Path
from engine import normalize
def load(path,code_col,label_col,source):
    path=Path(path)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    with path.open(encoding='utf-8-sig',newline='') as f:
        sample=f.read(8192);f.seek(0)
        dialect=csv.Sniffer().sniff(sample,delimiters=',;\t')
        rows=list(csv.DictReader(f,dialect=dialect))
    result={}
    for row in rows:
        code=row[code_col].strip();label=row[label_col].strip()
        if code and label:result.setdefault(normalize(label),[]).append({'code':code,'label':label,'source':source,'sha256':digest})
    return result
def qualify(candidates,index):
    return [{'label':label,'matches':index.get(normalize(label),[]),'status':'exact_source_match' if normalize(label) in index else 'manual_review'} for label in candidates]
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('csv');p.add_argument('code_col');p.add_argument('label_col');p.add_argument('source',choices=['ROME','ESCO'])
    p.add_argument('--output',required=True)
    a=p.parse_args()
    candidates=json.loads(Path(__file__).with_name('candidates-005.json').read_text())['jobs']
    Path(a.output).write_text(json.dumps(qualify(candidates,load(a.csv,a.code_col,a.label_col,a.source)),ensure_ascii=False,indent=2))
