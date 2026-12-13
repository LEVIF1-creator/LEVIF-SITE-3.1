import json,re,hashlib,urllib.request
from pathlib import Path
import xlrd
URL='https://www.insee.fr/fr/statistiques/fichier/2120875/naf2008_liste_n5.xls'
def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen(URL,timeout=60) as response:raw=response.read()
    (root/'naf2008_liste_n5.xls').write_bytes(raw)
    digest=hashlib.sha256(raw).hexdigest()
    book=xlrd.open_workbook(file_contents=raw)
    records={}
    for sheet in book.sheets():
        for i in range(sheet.nrows):
            cells=[str(x).strip() for x in sheet.row_values(i)]
            for j,cell in enumerate(cells[:-1]):
                code=cell.replace('.','').replace(' ','').upper()
                if re.fullmatch(r'\d{4}[A-Z]',code) and cells[j+1]:
                    records[code]={'code':code[:2]+'.'+code[2:],'label':cells[j+1],'source':'INSEE NAF rev.2','url':URL,'sha256':digest,'status':'official_activity_candidate_not_catalogue_approved'}
    assert len(records)>=500, f'Only {len(records)} subclasses parsed'
    data=sorted(records.values(),key=lambda x:x['code'])
    (root/'naf-all.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    (root/'domains-500.json').write_text(json.dumps(data[:500],ensure_ascii=False,indent=2))
    print('Official subclasses:',len(data),'candidate selection:',500)
if __name__=='__main__':
    import sys
    build(sys.argv[1])
