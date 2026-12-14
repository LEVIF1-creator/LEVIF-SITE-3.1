import math,json,sys
ENGINES={
 "couverture": (["surface","pente","recouvrement"],lambda surface,pente,recouvrement: surface*(1+pente*pente)**0.5*(1+recouvrement/100)),
 "debit": (["diametre_mm","vitesse"],lambda diametre_mm,vitesse: math.pi*(diametre_mm/2000)**2*vitesse*3600),
 "energie": (["watts","heures","appareils"],lambda watts,heures,appareils: watts*heures*appareils/1000),
 "charge": (["colis","kg_colis","tare"],lambda colis,kg_colis,tare: colis*kg_colis+tare),
 "cadence": (["pieces","secondes","pauses_min"],lambda pieces,secondes,pauses_min: pieces*secondes/60+pauses_min),
 "rendement": (["entree_kg","sortie_kg"],lambda entree_kg,sortie_kg: 100*sortie_kg/entree_kg),
 "surface": (["largeur","longueur","quantite","perte"],lambda largeur,longueur,quantite,perte: largeur*longueur*quantite*(1+perte/100)),
 "stockage": (["fichiers","mo_fichier","copies"],lambda fichiers,mo_fichier,copies: fichiers*mo_fichier*copies/1000),
 "planning": (["minutes","postes","duree"],lambda minutes,postes,duree: math.floor(minutes/duree)*postes),
 "cout": (["matiere","heures","tarif_h","frais"],lambda matiere,heures,tarif_h,frais: matiere+heures*tarif_h+frais),
}
def run(mode,d,factor=1):
 fields,fn=ENGINES[mode]
 if not isinstance(d,dict) or set(d)!=set(fields): raise ValueError('Champs invalides')
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Valeur invalide')
 if factor not in (1,1.1,1.2,1.3): raise ValueError('Coefficient invalide')
 try: result=fn(**d)*factor
 except ArithmeticError as e: raise ValueError('Calcul impossible') from e
 if not math.isfinite(result): raise ValueError('Resultat invalide')
 return result
if __name__=='__main__': print(json.dumps(run(sys.argv[1],json.loads(sys.argv[2]),float(sys.argv[3]) if len(sys.argv)>3 else 1)))
