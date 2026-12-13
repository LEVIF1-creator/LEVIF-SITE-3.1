import json,zipfile,hashlib,html
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SPECS=[
('hydro','Capteurs hydrologiques','reorder',['Sonde de niveau','Débitmètre','Pluviomètre']),
('ceramic','Atelier céramique','deviation',['Grès','Porcelaine','Faïence']),
('scenery','Décors audiovisuels','utilization',['Panneaux','Mobilier','Accessoires']),
('solar','Maintenance solaire','overdue',['Inspection','Nettoyage','Contrôle']),
('lab','Matériel scientifique','utilization',['Microscope','Balance','Spectromètre']),
('textile','Collecte textile','reorder',['Coton','Laine','Polyester'])]
def page(title,items,kind):
    cards=''.join('<li>'+html.escape(x)+'</li>' for x in items)
    if kind=='catalogue':
        body='<label>Recherche <input id="q"></label><ul>'+cards+'</ul><script>q.oninput=()=>document.querySelectorAll("li").forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(q.value.toLowerCase()))</script>'
    elif kind=='planning':
        body='<label>Date <input id="day" type="date"></label><label>Prestation <select id="service">'+''.join('<option>'+html.escape(x)+'</option>' for x in items)+'</select></label><button id="add">Ajouter localement</button><ul id="tasks"></ul><script>add.onclick=()=>{if(!day.value)return;let li=document.createElement("li");li.textContent=day.value+" — "+service.value;tasks.append(li)}</script>'
    else:
        body='<label>Quantité <input id="qty" type="number" min="0" value="1"></label><label>Prix unitaire indicatif <input id="price" type="number" min="0" value="10"></label><output id="total">10 €</output><script>function calc(){total.textContent=(Math.max(0,+qty.value)*Math.max(0,+price.value)).toFixed(2)+" €"}qty.oninput=price.oninput=calc</script>'
    return '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><style>body{font:18px system-ui;max-width:800px;margin:auto;padding:24px}label,output{display:block;margin:16px 0}input,button,select{font:inherit;max-width:100%}</style><h1>'+html.escape(title)+'</h1><p>Prototype local — données fictives</p>'+body+'</html>'
def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    template=(ROOT/'metric_template.txt').read_text()
    manifest=[]
    for key,title,mode,items in SPECS:
        specs={key+'-python':{'main.py':template.replace('MODE',repr(mode)),'sample.csv':'id,actual,limit\nA,80,100\nB,120,100\nC,1,0\n','README.md':'Python 3 : python main.py sample.csv. Mode '+mode+'. Prototype.'}}
        for kind in ('catalogue','planning','estimate'):
            specs[key+'-'+kind]={'index.html':page(title,items,kind),'README.md':'Ouvrir index.html. Fonction '+kind+' locale, sans serveur ni transaction réelle.'}
        for name,files in specs.items():
            p=root/(name+'.zip')
            with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as z:
                for n,v in files.items():z.writestr(n,v)
            manifest.append({'id':name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'status':'prototype'})
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
if __name__=='__main__':
    import sys
    build(sys.argv[1])
