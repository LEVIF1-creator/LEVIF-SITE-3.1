import json, math, sys
from pathlib import Path
SPECS=json.loads(Path(__file__).with_name("specifications.json").read_text())
def process(job, d):
 spec=next((s for s in SPECS if s[0]==job),None)
 if spec is None or not isinstance(d,dict) or set(d)!=set(spec[2]): raise ValueError("Champs invalides")
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError("Valeurs invalides")
 try:
  if job=="apiculture": v=d["miel_kg"]/d["ruches"]
  elif job=="maraichage": v=d["surface_m2"]*max(0,d["besoin_mm"]-d["pluie_mm"])
  elif job=="reliure": v=math.ceil(d["pages"]/d["pages_cahier"])*d["exemplaires"]
  elif job=="tapisserie": v=math.ceil(d["surface_m2"]*(1+d["perte_pct"]/100)/d["rouleau_m2"])
  elif job=="encadrement": v=2*(d["largeur_cm"]+d["hauteur_cm"])+d["marge_cm"]
  elif job=="blanchisserie": v=d["charge_kg"]*d["cycles"]*d["machines"]
 except ArithmeticError as e: raise ValueError("Calcul impossible") from e
 if not math.isfinite(v): raise ValueError("Résultat invalide")
 return {"resultat":round(v,2)}
if __name__=="__main__":
 if sys.argv[1:]==["--test"]:
  for job,_,sample,_,expected in SPECS: assert process(job,sample)=={"resultat":expected}
  print("6 examples passed")
 else: print(json.dumps(process(sys.argv[1],json.loads(Path(sys.argv[2]).read_text()))))
