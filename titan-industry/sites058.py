import json,sys,zipfile,hashlib,tempfile
from pathlib import Path
from html import escape
from playwright.sync_api import sync_playwright
SECTORS=[["fabricationboitearchivesphoto","fabrication boitearchivesphoto","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationcoffretnegatifs","fabrication coffretnegatifs","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationcadreexposition","fabrication cadreexposition","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationsupportmanuscrit","fabrication supportmanuscrit","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationvitrinepapier","fabrication vitrinepapier","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationchemiseconservation","fabrication chemiseconservation","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationpochetteestampe","fabrication pochetteestampe","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationboitegrandformat","fabrication boitegrandformat","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationsupportatlas","fabrication supportatlas","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationlutrinexposition","fabrication lutrinexposition","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationpassepartoutmuseum","fabrication passepartoutmuseum","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationboitepartition","fabrication boitepartition","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationclasseurplans","fabrication classeurplans","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationcoffretcartes","fabrication coffretcartes","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationsupportaffiche","fabrication supportaffiche","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"],["fabricationporteetiquettemusee","fabrication porteetiquettemusee","Prestations",["Étude","Réalisation","Contrôle"],"€ / prestation"]]
PALETTES=['#075985','#92400e','#581c87','#166534','#365314','#9f1239','#155e75','#4338ca']
def page(s,i,kind):
    slug,title,unit,items,rate=s
    options=''.join(f'<option>{escape(x)}</option>' for x in items)
    if kind=='catalogue':
        body='<label>Rechercher <input id="q"></label><section id="items">'+''.join(f'<article>{escape(x)}</article>' for x in items)+'</section>'
        js="q.oninput=()=>document.querySelectorAll('article').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(q.value.toLowerCase()))"
    elif kind=='planning':
        body=f'<label>Prestation <select id="service">{options}</select></label><label>Date <input type="date" id="day"></label><button id="go">Ajouter</button><ul id="result"></ul>'
        js="go.onclick=()=>{if(!day.value)return;let li=document.createElement('li');li.textContent=day.value+' — '+service.value;result.append(li)}"
    else:
        body=f'<label>{escape(unit)} <input id="qty" type="number" min="0" value="1"></label><label>Tarif indicatif ({escape(rate)}) <input id="rate" type="number" min="0" value="20"></label><button id="go">Estimer</button><output id="result"></output>'
        js="go.onclick=()=>{let a=Number(qty.value),b=Number(rate.value);result.textContent=a>=0&&b>=0?(a*b).toFixed(2)+' €':'Valeur invalide'}"
    return f'<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title><style>body{{margin:0;font:17px system-ui;background:#f8fafc;color:#172033}}header{{background:{PALETTES[i%len(PALETTES)]};color:white;padding:3rem 1rem}}main{{max-width:900px;margin:auto;padding:1rem}}label,article,output{{display:block;margin:1rem 0}}input,select,button{{font:inherit;max-width:100%;padding:.5rem}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1rem}}article{{padding:1rem;border:1px solid #bbb;border-radius:12px}}article[hidden]{{display:none}}</style><header><h1>{escape(title)}</h1><p>{kind.capitalize()} professionnel</p></header><main>{body}<p>Prototype local — données fictives, aucune transmission.</p></main><script>{js}</script></html>'
def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);manifest=[]
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for i,s in enumerate(SECTORS):
            for kind in ('catalogue','planning','estimation'):
                name=s[0]+'-'+kind;path=out/(name+'.zip')
                with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
                    z.writestr('index.html',page(s,i,kind));z.writestr('README.md',f'{s[1]} — {kind}. Extraire et ouvrir index.html. Fonctionnement local, données fictives. Aucun serveur ni réservation réelle.')
                with tempfile.TemporaryDirectory() as d:
                    with zipfile.ZipFile(path) as z:assert z.testzip() is None;z.extractall(d)
                    for width in (390,1280):
                        tab=browser.new_page(viewport={'width':width,'height':844});tab.goto((Path(d)/'index.html').as_uri())
                        if kind=='catalogue':
                            tab.fill('#q',s[3][0]);assert tab.locator('article:visible').count()==1
                        elif kind=='planning':
                            tab.fill('#day','2026-12-20');tab.click('#go');assert tab.locator('#result li').count()==1
                        else:
                            tab.fill('#qty','3');tab.click('#go');assert tab.locator('#result').inner_text()=='60.00 €'
                        tab.close()
                manifest.append({'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'browser':'passed'})
        browser.close()
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print('48 site ZIPs; 96 browser interaction checks passed')
if __name__=='__main__':build(sys.argv[1])
