import math,json,sys
FUNCTIONS={
 "FLUX-LOT031-viticulture-volume-cuve": (["litres","cuves"], lambda litres,cuves: litres*cuves),
 "FLUX-LOT031-viticulture-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT032-meunerie-rendement-mouture": (["grain_kg","taux_pct"], lambda grain_kg,taux_pct: grain_kg*taux_pct/100),
 "FLUX-LOT032-meunerie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT033-savonnerie-masse-lot": (["barres","grammes"], lambda barres,grammes: barres*grammes/1000),
 "FLUX-LOT033-savonnerie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT034-torrefaction-perte-torrefaction": (["grain_kg","perte_pct"], lambda grain_kg,perte_pct: grain_kg*(1-perte_pct/100)),
 "FLUX-LOT034-torrefaction-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT035-pisciculture-densite-bassin": (["poissons","volume_m3"], lambda poissons,volume_m3: poissons/volume_m3),
 "FLUX-LOT035-pisciculture-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT036-pepiniere-capacite-table": (["surface_m2","pot_m2"], lambda surface_m2,pot_m2: math.floor(surface_m2/pot_m2)),
 "FLUX-LOT036-pepiniere-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT037-gravure-temps-gravure": (["pieces","minutes_piece"], lambda pieces,minutes_piece: pieces*minutes_piece),
 "FLUX-LOT037-gravure-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT038-demenagement-volume-cartons": (["cartons","volume_m3"], lambda cartons,volume_m3: cartons*volume_m3),
 "FLUX-LOT038-demenagement-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT039-reprographie-temps-copies": (["copies","copies_min"], lambda copies,copies_min: copies/copies_min),
 "FLUX-LOT039-reprographie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT040-optique-stock-montures": (["stock","ventes"], lambda stock,ventes: stock-ventes),
 "FLUX-LOT040-optique-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT041-chapellerie-longueur-ruban": (["chapeaux","metres"], lambda chapeaux,metres: chapeaux*metres),
 "FLUX-LOT041-chapellerie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT042-miroiterie-masse-miroir": (["surface_m2","epaisseur_mm"], lambda surface_m2,epaisseur_mm: surface_m2*epaisseur_mm*2.5),
 "FLUX-LOT042-miroiterie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT043-ebavurage-temps-serie": (["pieces","secondes"], lambda pieces,secondes: pieces*secondes/60),
 "FLUX-LOT043-ebavurage-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT044-affutage-capacite-poste": (["heures","minutes_piece"], lambda heures,minutes_piece: math.floor(heures*60/minutes_piece)),
 "FLUX-LOT044-affutage-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT045-teinturerie-volume-bain": (["textile_kg","litres_kg"], lambda textile_kg,litres_kg: textile_kg*litres_kg),
 "FLUX-LOT045-teinturerie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT046-confiserie-nombre-sachets": (["masse_kg","grammes"], lambda masse_kg,grammes: math.floor(masse_kg*1000/grammes)),
 "FLUX-LOT046-confiserie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT047-conditionnement-nombre-caisses": (["unites","capacite"], lambda unites,capacite: math.ceil(unites/capacite)),
 "FLUX-LOT047-conditionnement-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT048-cartonnage-surface-carton": (["pieces","surface_m2"], lambda pieces,surface_m2: pieces*surface_m2),
 "FLUX-LOT048-cartonnage-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT049-distillerie-volume-alcool-pur": (["litres","degre_pct"], lambda litres,degre_pct: litres*degre_pct/100),
 "FLUX-LOT049-distillerie-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
 "FLUX-LOT050-reliure-longueur-fil": (["cahiers","metres_cahier"], lambda cahiers,metres_cahier: cahiers*metres_cahier),
 "FLUX-LOT050-reliure-cout-production": (["quantite","cout_unitaire","charges"], lambda quantite,cout_unitaire,charges: quantite*cout_unitaire+charges),
}
def process(key,d):
 fields,fn=FUNCTIONS[key]
 if set(d)!=set(fields) or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Champs invalides')
 result=fn(**d)
 if not math.isfinite(result) or result<0: raise ValueError('Resultat invalide')
 return round(result,8)
if __name__=='__main__': print(json.dumps(process(sys.argv[1],json.loads(sys.argv[2]))))
