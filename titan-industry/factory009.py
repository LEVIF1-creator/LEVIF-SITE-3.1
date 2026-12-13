import json,zipfile,hashlib,html
from pathlib import Path
from factory008 import page
ROOT=Path(__file__).resolve().parent
SECTORS=[
('vitrail','Restauration de vitraux',['Diagnostic','Dépose','Restauration']),
('braille','Impression braille',['Livre','Notice','Signalétique']),
('hydroponie','Serres hydroponiques',['Pompe','Capteur','Filtre']),
('textile','Recyclage textile',['Tri','Collecte','Contrôle']),
('optique','Bancs optiques',['Calibration','Inspection','Réparation']),
('mobilite','Mobilité adaptée',['Fauteuil','Rampe','Batterie']),
('musee','Collections muséales',['Inventaire','Conservation','Prêt']),
('froid','Chambres froides mobiles',['Location','Entretien','Transport']),
('acoustique','Mesure acoustique',['Capteur','Rapport','Audit']),
('ceramique','Fabrication céramique',['Moulage','Cuisson','Contrôle']),
('scenique','Équipements scéniques',['Levage','Éclairage','Décor']),
('eau','Traitement des eaux',['Filtration','Analyse','Maintenance'])]
def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for i,(key,title,items) in enumerate(SECTORS):
        specs={key+'-priority':{'main.py':(ROOT/'priority_template.txt').read_text(),'sample.csv':'id,due,as_of,priority\nA,2026-01-01,2026-01-04,3\nB,2026-01-05,2026-01-04,2\nC,bad,2026-01-04,1\n','README.md':'Python 3. Exécuter python main.py sample.csv. Priorisation indicative des retards; dates explicites.'}}
        for kind in ('catalogue','planning','estimate'):
            body=page(title,items,kind).replace('<style>','<style>:root{--accent:'+['#174d68','#765027','#315e45','#713d62'][i%4]+'}h1{color:var(--accent)}button{background:var(--accent);color:white;padding:10px;border:0;border-radius:6px}')
            specs[key+'-'+kind]={'index.html':body,'README.md':'Ouvrir index.html. Prototype local '+kind+'; données fictives.'}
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
