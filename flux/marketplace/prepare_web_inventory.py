"""Import original FLUX V2 inventory into a separate, read-only catalogue.
No fabricated products, no payment activation, no changes to existing DB.
Usage: python prepare_web_inventory.py ORIGINAL_REGISTER.json OUTPUT.json
"""
import json,sys,pathlib,re
def prepare(rows):
    seen=set(); result=[]
    for r in rows:
        sku=r['id']
        if sku in seen or not re.fullmatch(r'[A-Za-z0-9_.:-]+',sku): raise ValueError(sku)
        seen.add(sku)
        tier=sku.rsplit('-',1)[-1]
        if tier not in ('essentiel','signature','prestige'): raise ValueError(tier)
        result.append(dict(sku=sku,title=sku.removeprefix('FLX-WEB-').rsplit('-',1)[0].replace('-',' '),tier=tier,lot=r['lot'],price_cents=None,available=False))
    return result
if __name__=='__main__':
    source,target=map(pathlib.Path,sys.argv[1:])
    rows=prepare(json.loads(source.read_text()))
    with target.open('x',encoding='utf-8') as f: json.dump(rows,f,ensure_ascii=False)
    print(len(rows))
