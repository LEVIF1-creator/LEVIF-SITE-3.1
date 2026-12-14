import json, math, sys
from datetime import date
def run(mode, rows):
 if not isinstance(rows,list): raise ValueError('Liste attendue')
 def n(r,k):
  v=r[k]
  if type(v) not in (int,float) or not math.isfinite(v) or v<0: raise ValueError(k)
  return v
 if mode=='doublons':
  seen=set(); out=[]
  for r in rows:
   k=r['reference'].strip().casefold()
   if k in seen: out.append(r['reference'])
   seen.add(k)
  return out
 if mode=='abc-stock':
  a=sorted([(r['reference'],n(r,'quantite')*n(r,'prix')) for r in rows],key=lambda x:-x[1]); total=sum(v for _,v in a); cumul=0; out=[]
  for k,v in a:
   out.append([k,'A' if total and cumul/total<.8 else 'B' if total and cumul/total<.95 else 'C']); cumul+=v
  return out
 if mode=='planning-sequentiel':
  t=0; out=[]
  for r in rows:
   end=t+n(r,'minutes'); out.append([r['reference'],t,end]); t=end
  return out
 if mode=='allocation-stock':
  stock=n(rows[0],'stock') if rows else 0; out=[]
  for r in rows:
   q=min(stock,n(r,'demande')); stock-=q; out.append([r['reference'],q,r['demande']-q])
  return out
 if mode=='consolidation-fournisseurs':
  out={}
  for r in rows: out[r['fournisseur']]=out.get(r['fournisseur'],0)+n(r,'montant')
  return out
 if mode=='selection-devis': return min(rows,key=lambda r:n(r,'prix')+n(r,'livraison'))['reference'] if rows else None
 if mode=='retards-commandes': return [r['reference'] for r in rows if date.fromisoformat(r['livraison'])<date.fromisoformat(r['reference_date']) and not r['livre']]
 if mode=='controle-inventaire': return [[r['reference'],n(r,'compte')-n(r,'theorique')] for r in rows if n(r,'compte')!=n(r,'theorique')]
 if mode=='lots-expiration': return [r['reference'] for r in sorted(rows,key=lambda r:date.fromisoformat(r['expiration'])) if n(r,'stock')>0]
 if mode=='besoins-composants':
  out={}
  for r in rows: out[r['composant']]=out.get(r['composant'],0)+n(r,'production')*n(r,'unites')
  return out
 if mode=='suivi-acomptes': return [[r['reference'],max(0,n(r,'facture')-n(r,'verse'))] for r in rows if n(r,'facture')>n(r,'verse')]
 if mode=='controle-budget': return [[r['reference'],n(r,'reel')-n(r,'budget')] for r in rows if n(r,'reel')>n(r,'budget')]
 if mode=='charge-equipes':
  out={}
  for r in rows: out[r['equipe']]=out.get(r['equipe'],0)+n(r,'heures')
  return out
 if mode=='tri-incidents': return [r['reference'] for r in sorted(rows,key=lambda r:(-n(r,'gravite'),-n(r,'urgence'))) ]
 if mode=='controle-documents': return [[r['reference'],sorted(set(r['requis'])-set(r['presents']))] for r in rows if set(r['requis'])-set(r['presents'])]
 if mode=='suivi-maintenance': return [r['reference'] for r in rows if n(r,'compteur')>=n(r,'prochaine_revision')]
 if mode=='analyse-retours':
  out={}
  for r in rows: out[r['motif']]=out.get(r['motif'],0)+n(r,'quantite')
  return out
 if mode=='rapprochement-factures': return [r['reference'] for r in rows if abs(n(r,'facture')-n(r,'commande'))>.01]
 if mode=='controle-capacite': return [[r['reference'],n(r,'charge')-n(r,'capacite')] for r in rows if n(r,'charge')>n(r,'capacite')]
 if mode=='suivi-objectifs': return [[r['reference'],round(100*n(r,'realise')/n(r,'objectif'),2)] for r in rows if n(r,'objectif')>0]
 raise ValueError('Mode inconnu')
if __name__=='__main__': print(json.dumps(run(sys.argv[1],json.load(open(sys.argv[2],encoding='utf-8'))),ensure_ascii=False))
