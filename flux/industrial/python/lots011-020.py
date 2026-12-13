import json, math, sys
SAMPLES={"horlogerie-autonomie-reserve":{"reserve_heures":48,"usage_heures":12},"vannerie-longueur-brins":{"brins":40,"longueur_cm":80},"lutherie-cout-cordes":{"jeux":12,"prix_jeu":8},"mosaique-nombre-tesselles":{"surface_cm2":1000,"tesselle_cm2":4},"sellerie-surface-cuir":{"pieces":8,"surface_piece":0.5,"perte_pct":20},"broderie-temps-machine":{"points":12000,"points_minute":600},"horticulture-volume-substrat":{"pots":120,"litres_pot":3},"metallerie-masse-plaque":{"surface_m2":2,"epaisseur_mm":3,"densite":7850},"ceramique-charge-four":{"pieces":20,"masse_kg":0.8},"marqueterie-surface-placage":{"panneaux":10,"surface_m2":0.4,"perte_pct":15}}
def process(job,d):
 if job not in SAMPLES or not isinstance(d,dict) or set(d)!=set(SAMPLES[job]): raise ValueError('Champs invalides')
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Valeurs invalides')
 if job=="horlogerie-autonomie-reserve": v=max(0,d["reserve_heures"]-d["usage_heures"])
 elif job=="vannerie-longueur-brins": v=d["brins"]*d["longueur_cm"]/100
 elif job=="lutherie-cout-cordes": v=d["jeux"]*d["prix_jeu"]
 elif job=="mosaique-nombre-tesselles": v=math.ceil(d["surface_cm2"]/d["tesselle_cm2"])
 elif job=="sellerie-surface-cuir": v=d["pieces"]*d["surface_piece"]*(1+d["perte_pct"]/100)
 elif job=="broderie-temps-machine": v=d["points"]/d["points_minute"]
 elif job=="horticulture-volume-substrat": v=d["pots"]*d["litres_pot"]
 elif job=="metallerie-masse-plaque": v=d["surface_m2"]*d["epaisseur_mm"]/1000*d["densite"]
 elif job=="ceramique-charge-four": v=d["pieces"]*d["masse_kg"]
 elif job=="marqueterie-surface-placage": v=d["panneaux"]*d["surface_m2"]*(1+d["perte_pct"]/100)
 if not math.isfinite(v): raise ValueError('Résultat invalide')
 return {'resultat':round(v,2)}
if __name__=='__main__':
 print(json.dumps(process(sys.argv[1],json.loads(sys.argv[2]))))
