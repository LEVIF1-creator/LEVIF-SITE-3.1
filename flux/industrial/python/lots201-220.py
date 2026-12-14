import math,json,sys
FUNCTIONS={
 "FLUX-LOT201-irrigation-debit": (["volume_l","duree_min"], lambda volume_l,duree_min: volume_l/duree_min),
 "FLUX-LOT202-photovoltaïque-energie": (["puissance_kw","heures","rendement_pct"], lambda puissance_kw,heures,rendement_pct: puissance_kw*heures*rendement_pct/100),
 "FLUX-LOT203-transport-carburant": (["distance_km","litres_100km"], lambda distance_km,litres_100km: distance_km*litres_100km/100),
 "FLUX-LOT204-imprimerie-papier": (["pages","exemplaires","pages_feuille"], lambda pages,exemplaires,pages_feuille: math.ceil(pages/pages_feuille)*exemplaires),
 "FLUX-LOT205-froid-energie": (["puissance_kw","heures","cycle_pct"], lambda puissance_kw,heures,cycle_pct: puissance_kw*heures*cycle_pct/100),
 "FLUX-LOT206-textile-masse": (["surface_m2","grammage_g_m2"], lambda surface_m2,grammage_g_m2: surface_m2*grammage_g_m2/1000),
 "FLUX-LOT207-logistique-palettes": (["cartons","capacite"], lambda cartons,capacite: math.ceil(cartons/capacite)),
 "FLUX-LOT208-peinture-volume": (["surface_m2","couches","rendement_m2_l"], lambda surface_m2,couches,rendement_m2_l: surface_m2*couches/rendement_m2_l),
 "FLUX-LOT209-menuiserie-volume": (["longueur_m","largeur_m","epaisseur_m","pieces"], lambda longueur_m,largeur_m,epaisseur_m,pieces: longueur_m*largeur_m*epaisseur_m*pieces),
 "FLUX-LOT210-restauration-portions": (["masse_kg","portion_g"], lambda masse_kg,portion_g: math.floor(masse_kg*1000/portion_g)),
 "FLUX-LOT211-audio-stockage": (["debit_kbps","minutes"], lambda debit_kbps,minutes: debit_kbps*60*minutes/8000),
 "FLUX-LOT212-evenementiel-chaises": (["invites","reserve_pct"], lambda invites,reserve_pct: math.ceil(invites+invites*reserve_pct/100)),
 "FLUX-LOT213-nettoyage-temps": (["surface_m2","cadence_m2_h"], lambda surface_m2,cadence_m2_h: surface_m2/cadence_m2_h),
 "FLUX-LOT214-jardinage-substrat": (["surface_m2","profondeur_cm"], lambda surface_m2,profondeur_cm: surface_m2*profondeur_cm*10),
 "FLUX-LOT215-emballage-film": (["colis","metres_colis"], lambda colis,metres_colis: colis*metres_colis),
 "FLUX-LOT216-location-occupation": (["jours_loues","jours_disponibles"], lambda jours_loues,jours_disponibles: 100*jours_loues/jours_disponibles),
 "FLUX-LOT217-reprographie-cout": (["copies","prix_copie","forfait"], lambda copies,prix_copie,forfait: copies*prix_copie+forfait),
 "FLUX-LOT218-atelier-charge": (["pieces","minutes_piece","postes"], lambda pieces,minutes_piece,postes: pieces*minutes_piece/60/postes),
 "FLUX-LOT219-commerce-rotation": (["ventes_annuelles","stock_moyen"], lambda ventes_annuelles,stock_moyen: ventes_annuelles/stock_moyen),
 "FLUX-LOT220-verrerie-masse": (["surface_m2","epaisseur_mm"], lambda surface_m2,epaisseur_mm: surface_m2*epaisseur_mm*2.5),
}
def run(key,d):
 fields,fn=FUNCTIONS[key]
 if not isinstance(d,dict) or set(d)!=set(fields): raise ValueError('Champs invalides')
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Valeur invalide')
 try: result=fn(**d)
 except ArithmeticError as e: raise ValueError('Calcul impossible') from e
 if not math.isfinite(result) or result<0: raise ValueError('Resultat invalide')
 return result
if __name__=='__main__': print(json.dumps(run(sys.argv[1],json.load(open(sys.argv[2],encoding='utf-8')))))
