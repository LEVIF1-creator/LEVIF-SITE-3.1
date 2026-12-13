from pathlib import Path
import json,html,shutil
R=Path(__file__).parent
# Each module has an independent calculation and domain-specific inputs.
rows=[
('Débit de barres','Longueur (m)','Longueur barre (m)',12,6,'Math.ceil(a/b)','barres'),
('Dilution analytique','Concentration initiale','Facteur de dilution',100,5,'a/b','concentration finale'),
('Surface utile','Surface brute (m²)','Part perdue (%)',100,15,'a*(1-b/100)','m²'),
('Densité de plantation','Surface (m²)','Espacement (m)',100,2,'Math.ceil(a/(b*b))','plants'),
('Métrage de tissu','Largeur totale (m)','Largeur du rouleau (m)',8,1.4,'Math.ceil(a/b)','lés'),
('Puissance électrique indicative','Tension (V)','Courant (A)',230,10,'a*b','W'),
('Volume bassin rectangulaire','Surface (m²)','Profondeur moyenne (m)',32,1.5,'a*b','m³'),
('Retrait céramique','Dimension finale (cm)','Retrait (%)',20,10,'a/(1-b/100)','cm avant cuisson'),
('Stockage photo','Nombre de photos','Taille moyenne (Mo)',500,24,'a*b/1000','Go'),
('Surface voile triangulaire','Base (m)','Hauteur (m)',4,8,'a*b/2','m²'),
('Hydratation pâte','Farine (g)','Hydratation (%)',1000,65,'a*b/100','g eau'),
('Allure moyenne','Distance (km)','Durée (min)',10,50,'b/a','min/km'),
('Masse métal indicative','Volume (cm³)','Densité (g/cm³)',2,19.3,'a*b','g'),
('Échelle plan','Distance réelle (m)','Dénominateur échelle',25,100,'a*100/b','cm plan'),
('Consommation carburant','Distance (km)','Consommation (L/100 km)',350,6.5,'a*b/100','L'),
('Flux lumineux indicatif','Surface (m²)','Éclairement cible (lux)',20,300,'a*b','lumens utiles'),
('Imposition papier','Exemplaires','Pages par feuille',1000,4,'Math.ceil(a/b)','feuilles'),
('Répartition bouquets','Tiges disponibles','Tiges par bouquet',120,12,'Math.floor(a/b)','bouquets'),
('Temps de soudage théorique','Longueur cordon (mm)','Vitesse (mm/min)',1200,300,'a/b','min'),
('Budget séjour','Nuits','Budget nuit (€)',5,90,'a*b','€'),
('Planning séances','Séances','Durée (min)',8,45,'a*b/60','heures'),
('Budget transfert','Données (Go)','Débit (Mbit/s)',10,100,'a*8000/b/60','min théoriques'),
('Inventaire corde','Longueur disponible (m)','Longueur par tronçon (m)',100,15,'Math.floor(a/b)','tronçons (hors sécurité)'),
('Conditionnement miel','Masse miel (kg)','Masse pot (g)',25,250,'Math.floor(a*1000/b)','pots'),
('Longueur vibrante','Diapason (mm)','Numéro de frette',650,12,'a/Math.pow(2,b/12)','mm'),
('Volume déménagement','Cartons','Volume carton (m³)',40,.08,'a*b','m³'),
('Masse vitrage indicative','Surface (m²)','Épaisseur (mm)',2,6,'a*b*2.5','kg'),
('Portions traiteur','Convives','Portion (g)',80,150,'a*b/1000','kg'),
('Durée numérisation','Pages','Cadence (pages/min)',1200,30,'a/b','min'),
('Cadence robot théorique','Durée cycle (s)','Temps disponible (h)',12,8,'Math.floor(b*3600/a)','cycles')]
def build(source):
 for i,row in enumerate(rows,1):
  title,la,lb,a,b,expr,unit=row
  for tier in ['essentiel','signature','prestige']:
   src=source/f'demos/{i:02}/{tier}/index.html'; dst=R/f'demos/{i:02}/{tier}/index.html';dst.parent.mkdir(parents=True,exist_ok=True)
   extra='<button type="button" id="save-module">Exporter le calcul</button>' if tier=='prestige' else ''
   history='<button type="button" id="record-module">Ajouter au comparatif</button><ol id="module-history"></ol>' if tier!='essentiel' else ''
   markup=f'''<section class="module" id="specialite"><h2>{title}</h2><p>Outil indicatif, hors validation professionnelle.</p><form id="special-form"><label>{la}<input id="ma" type="number" min="0.000001" step="any" required value="{a}"></label><label>{lb}<input id="mb" type="number" min="0.000001" step="any" required value="{b}"></label><button>Calculer</button></form><p><output id="module-result" aria-live="polite"></output> {unit}</p>{history}{extra}</section>'''
   js=f'''<script>(()=>{{const el=id=>document.getElementById(id);let last=null;const form=el('special-form');function calculate(){{last=null;const a=Number(el('ma').value),b=Number(el('mb').value);if(!form.checkValidity()||!Number.isFinite(a)||!Number.isFinite(b)||({str(i in [3,8]).lower()}&&b>=100)){{el('module-result').textContent='Valeurs invalides';return;}}const value={expr};if(!Number.isFinite(value)||value<0){{el('module-result').textContent='Valeurs invalides';return;}}last={{module:{json.dumps(title)},a,b,value,unit:{json.dumps(unit)}}};el('module-result').textContent=value.toFixed(3);}}form.addEventListener('submit',e=>{{e.preventDefault();calculate()}});form.addEventListener('input',()=>{{last=null;el('module-result').textContent='Recalcul nécessaire'}});el('record-module')?.addEventListener('click',()=>{{if(!last)return;const li=document.createElement('li');li.textContent=last.a+' / '+last.b+' : '+last.value.toFixed(3);el('module-history').append(li)}});el('save-module')?.addEventListener('click',()=>{{if(!last)return;const u=URL.createObjectURL(new Blob([JSON.stringify(last,null,2)],{{type:'application/json'}}));const link=document.createElement('a');link.href=u;link.download='calcul-metier.json';link.click();URL.revokeObjectURL(u)}});calculate();}})()</script>'''
   s=src.read_text();s=s.replace('</main>',markup+'</main>');s+=js;dst.write_text(s)
if __name__=='__main__':
 import sys
 build(Path(sys.argv[1]) if len(sys.argv)>1 else R.parent/'FLUX-Web-V3.2')
 (R/'modules.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
