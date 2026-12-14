import json,sys,math
from datetime import date

def process(mode, rows):
 if not isinstance(rows,list): raise ValueError('Liste attendue')
 seen=set(); result=[]
 for r in rows:
  if not isinstance(r,dict) or not isinstance(r.get('id'),str) or not r['id'] or r['id'] in seen: raise ValueError('Identifiant invalide ou duplique')
  seen.add(r['id'])
  if mode=='controle-echeances':
   delta=(date.fromisoformat(r['echeance'])-date.fromisoformat(r['reference'])).days
   result.append({'id':r['id'],'jours':delta,'alerte':delta<0})
  elif mode=='rapprochement-quantites':
   a,b=r['prevu'],r['reel']
   if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in (a,b)): raise ValueError('Quantite invalide')
   result.append({'id':r['id'],'ecart':b-a,'conforme':a==b})
  elif mode=='priorisation-interventions':
   p=r['priorite']; h=r['heures']
   if type(p)!=int or not 1<=p<=5 or type(h) not in (int,float) or not math.isfinite(h) or h<0: raise ValueError('Priorite invalide')
   result.append({'id':r['id'],'priorite':p,'heures':h})
  else: raise ValueError('Mode inconnu')
 return sorted(result,key=lambda r:(-r['priorite'],r['heures'],r['id'])) if mode=='priorisation-interventions' else result

if __name__=="__main__": print(json.dumps(process(sys.argv[1],json.load(open(sys.argv[2],encoding="utf-8")))))
