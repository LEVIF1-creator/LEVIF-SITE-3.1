import json,sys,math

def run(mode,rows):
 if not isinstance(rows,list): raise ValueError("Liste attendue")
 out=[]; seen=set()
 for r in rows:
  if not isinstance(r,dict) or not isinstance(r.get("id"),str) or not r["id"] or r["id"] in seen: raise ValueError("ID invalide")
  seen.add(r["id"])
  def n(k):
   v=r[k]
   if type(v) not in (int,float) or not math.isfinite(v) or v<0: raise ValueError(k)
   return v
  if mode=="seuil-reapprovisionnement":
   stock=n("stock"); seuil=n("seuil"); cible=n("cible")
   if cible<seuil: raise ValueError("cible")
   v=max(0,cible-stock) if stock<=seuil else 0
  elif mode=="marge-prestation":
   v=round(n("recette")-n("cout_direct")-n("charges"),2)
  elif mode=="capacite-planning":
   v=max(0,n("heures_disponibles")-n("heures_reservees"))
  elif mode=="controle-qualite":
   v=abs(n("mesure")-n("cible"))<=n("tolerance")
  else: raise ValueError("mode")
  out.append({"id":r["id"],"resultat":v})
 return out
if __name__=="__main__": print(json.dumps(run(sys.argv[1],json.load(open(sys.argv[2],encoding="utf-8")))))
