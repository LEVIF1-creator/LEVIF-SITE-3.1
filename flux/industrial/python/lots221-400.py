import math,json,sys
ENGINES={
 "debit-air": (["volume_m3","renouvellements_h"],lambda volume_m3,renouvellements_h: volume_m3*renouvellements_h),
 "energie-thermique": (["masse_kg","chaleur_kj_kg_k","delta_k"],lambda masse_kg,chaleur_kj_kg_k,delta_k: masse_kg*chaleur_kj_kg_k*delta_k/3600),
 "surface-cylindre": (["diametre_m","longueur_m"],lambda diametre_m,longueur_m: math.pi*diametre_m*longueur_m),
 "volume-cylindre": (["diametre_m","hauteur_m"],lambda diametre_m,hauteur_m: math.pi*(diametre_m/2)**2*hauteur_m*1000),
 "masse-lineaire": (["section_mm2","longueur_m","densite_kg_m3"],lambda section_mm2,longueur_m,densite_kg_m3: section_mm2*longueur_m*densite_kg_m3/1000000),
 "taux-rebut": (["rebuts","total"],lambda rebuts,total: 100*rebuts/total),
 "temps-changement": (["series","minutes_reglage","pieces","cadence_h"],lambda series,minutes_reglage,pieces,cadence_h: series*minutes_reglage/60+pieces/cadence_h),
 "cout-kilometrique": (["km","carburant_eur_km","entretien_eur_km","forfait_eur"],lambda km,carburant_eur_km,entretien_eur_km,forfait_eur: km*(carburant_eur_km+entretien_eur_km)+forfait_eur),
 "charge-stockage": (["objets","volume_objet_m3","taux_remplissage_pct"],lambda objets,volume_objet_m3,taux_remplissage_pct: objets*volume_objet_m3*100/taux_remplissage_pct),
 "temps-numerisation": (["pages","pages_min","minutes_preparation"],lambda pages,pages_min,minutes_preparation: pages/pages_min+minutes_preparation),
 "resolution-image": (["largeur_cm","dpi"],lambda largeur_cm,dpi: math.ceil(largeur_cm/2.54*dpi)),
 "debit-video": (["debit_mbps","minutes"],lambda debit_mbps,minutes: debit_mbps*minutes*60/8000),
 "rendement-surface": (["surface_m2","unite_m2","perte_pct"],lambda surface_m2,unite_m2,perte_pct: math.ceil(surface_m2*(1+perte_pct/100)/unite_m2)),
 "volume-remblai": (["longueur_m","largeur_m","profondeur_m","foisonnement_pct"],lambda longueur_m,largeur_m,profondeur_m,foisonnement_pct: longueur_m*largeur_m*profondeur_m*(1+foisonnement_pct/100)),
 "temps-arrosage": (["surface_m2","besoin_mm","debit_l_min"],lambda surface_m2,besoin_mm,debit_l_min: surface_m2*besoin_mm/debit_l_min),
 "densite-plantation": (["surface_m2","espacement_ligne_m","espacement_plant_m"],lambda surface_m2,espacement_ligne_m,espacement_plant_m: math.floor(surface_m2/(espacement_ligne_m*espacement_plant_m))),
 "masse-seche": (["masse_initiale_kg","humidite_pct"],lambda masse_initiale_kg,humidite_pct: masse_initiale_kg*(1-humidite_pct/100)),
 "dilution": (["volume_final_l","concentration_finale_pct","concentration_stock_pct"],lambda volume_final_l,concentration_finale_pct,concentration_stock_pct: volume_final_l*concentration_finale_pct/concentration_stock_pct),
 "rendement-lot": (["masse_utile_kg","masse_entree_kg"],lambda masse_utile_kg,masse_entree_kg: 100*masse_utile_kg/masse_entree_kg),
 "cout-portion": (["cout_lot_eur","portions"],lambda cout_lot_eur,portions: cout_lot_eur/portions),
 "capacite-service": (["minutes_ouverture","minutes_pause","minutes_service","postes"],lambda minutes_ouverture,minutes_pause,minutes_service,postes: math.floor((minutes_ouverture-minutes_pause)/minutes_service)*postes),
 "taux-occupation": (["unites_occupees","unites_disponibles"],lambda unites_occupees,unites_disponibles: 100*unites_occupees/unites_disponibles),
 "point-mort": (["charges_fixes_eur","prix_eur","cout_variable_eur"],lambda charges_fixes_eur,prix_eur,cout_variable_eur: math.ceil(charges_fixes_eur/(prix_eur-cout_variable_eur))),
 "delai-stock": (["stock","consommation_jour"],lambda stock,consommation_jour: stock/consommation_jour),
 "cout-heure": (["charges_eur","heures_facturables"],lambda charges_eur,heures_facturables: charges_eur/heures_facturables),
 "longueur-coupe": (["pieces","longueur_m","marge_m"],lambda pieces,longueur_m,marge_m: pieces*(longueur_m+marge_m)),
 "couverture-reseau": (["segments","longueur_m","reserve_pct"],lambda segments,longueur_m,reserve_pct: segments*longueur_m*(1+reserve_pct/100)),
 "disponibilite": (["heures_planifiees","heures_arret"],lambda heures_planifiees,heures_arret: 100*(heures_planifiees-heures_arret)/heures_planifiees),
 "cadence-effective": (["cadence_nominale_h","disponibilite_pct","qualite_pct"],lambda cadence_nominale_h,disponibilite_pct,qualite_pct: cadence_nominale_h*disponibilite_pct*qualite_pct/10000),
 "volume-collecte": (["bacs","volume_bac_l","remplissage_pct"],lambda bacs,volume_bac_l,remplissage_pct: bacs*volume_bac_l*remplissage_pct/100),
}
def run(mode,d):
 fields,fn=ENGINES[mode]
 if not isinstance(d,dict) or set(d)!=set(fields): raise ValueError('Champs invalides')
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Valeur invalide')
 if any(d[k]>100 for k in fields if k.endswith('_pct')): raise ValueError('Pourcentage invalide')
 try: result=fn(**d)
 except ArithmeticError as e: raise ValueError('Calcul impossible') from e
 if not math.isfinite(result) or result<0: raise ValueError('Resultat invalide')
 return result
if __name__=='__main__': print(json.dumps(run(sys.argv[1],json.load(open(sys.argv[2],encoding='utf-8')))))
