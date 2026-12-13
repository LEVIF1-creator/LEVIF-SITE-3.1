import json, zipfile, hashlib, html
from pathlib import Path
DOMAINS={'materials':('Matériaux de réemploi',['Bois','Briques','Portes']), 'sensors':('Location de capteurs',['Température','Humidité','Vibration']), 'scenery':('Réemploi de décors',['Mobilier','Panneaux','Accessoires'])}
PYTHON="""import csv,json,sys,math
def run(path):
    out=[]
    with open(path,encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f):
            try:
                a,b=float(r['actual']),float(r['reference'])
                if not math.isfinite(a) or not math.isfinite(b) or a<0 or b<=0:raise ValueError('invalid values')
                out.append({'id':r['id'],'METRIC':round(EXPRESSION,4)})
            except (ValueError,KeyError,TypeError) as e:out.append({'id':r.get('id'),'error':str(e)})
    return out
if __name__=='__main__':print(json.dumps(run(sys.argv[1])))
"""
def web(title,items,tier):
    cards=''.join('<article><h2>'+html.escape(x)+'</h2><p>Exemple de catalogue</p></article>' for x in items)
    extra=''
    if tier!='essentiel':extra='<label>Recherche <input id="q"></label><script>document.querySelector("#q").oninput=e=>document.querySelectorAll("article").forEach(a=>a.hidden=!a.textContent.toLowerCase().includes(e.target.value.toLowerCase()))</script>'
    if tier=='prestige':extra+='<section><h2>Estimation indicative</h2><label>Quantité <input id="qty" type="number" min="0" value="1"></label><output id="total">10 €</output><script>document.querySelector("#qty").oninput=e=>document.querySelector("#total").textContent=Math.max(0,Number(e.target.value))*10+" €"</script></section>'
    return '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><style>body{font:18px system-ui;max-width:900px;margin:auto;padding:24px;color:#234;background:#eef}article,section{background:white;padding:20px;margin:12px 0;border-radius:12px}input{font:inherit;max-width:100%}</style><h1>'+html.escape(title)+'</h1><p>Prototype — données fictives</p>'+cards+extra+'</html>'
def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    specs={}
    for key,(title,items) in DOMAINS.items():
        for tier in ('essentiel','signature','prestige'):
            specs[key+'-'+tier]={'index.html':web(title,items,tier),'README.md':'Ouvrir index.html. Prototype '+tier+'; données fictives, aucune transaction réelle.'}
    for key,metric,expr in [('capacity','ratio','a/b'),('stock','shortfall','max(0,b-a)'),('budget','variance','a-b')]:
        specs['python-'+key]={'main.py':PYTHON.replace('METRIC',metric).replace('EXPRESSION',expr),'sample.csv':'id,actual,reference\nA,80,100\nB,1,0\n','README.md':'Exécuter python main.py sample.csv. Indicateur '+metric+'; Python 3, aucune dépendance.'}
    manifest=[]
    for name,files in specs.items():
        path=root/(name+'.zip')
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            for filename,content in files.items():z.writestr(filename,content)
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
        manifest.append({'id':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'status':'prototype'})
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
if __name__=='__main__':
    import sys
    build(sys.argv[1])
