import json,sys
def run(mode,rows):
 if not isinstance(rows,list): raise ValueError('Liste requise')
 seen=set()
 for r in rows:
  if not isinstance(r,dict) or set(r)!= {'id','facture','paye','jours'} or not isinstance(r['id'],str) or not r['id'] or r['id'] in seen: raise ValueError('Identifiant ou champs invalides')
  seen.add(r['id'])
  if any(type(r[k]) is not int or r[k]<0 for k in ('facture','paye','jours')): raise ValueError('Entiers positifs requis')
 debt=lambda r:max(0,r['facture']-r['paye'])
 credit=lambda r:max(0,r['paye']-r['facture'])
 d=sum(map(debt,rows)); f=sum(r['facture'] for r in rows); p=sum(r['paye'] for r in rows)
 return {
 'impayes':lambda:d,'surpaiements':lambda:sum(map(credit,rows)),
 'factures-ouvertes':lambda:[r['id'] for r in rows if debt(r)],
 'factures-soldees':lambda:[r['id'] for r in rows if not debt(r)],
 'retards-paiement':lambda:[r['id'] for r in rows if debt(r) and r['jours']],
 'balance-agee':lambda:sum(debt(r) for r in rows if r['jours']>=30),
 'encaissements':lambda:p,'facturation':lambda:f,
 'taux-recouvrement':lambda:(f-d)/f if f else None,
 'priorite-recouvrement':lambda:[r['id'] for r in sorted(rows,key=lambda r:r['jours']*debt(r),reverse=True) if debt(r)],
 'anciennete-max':lambda:max((r['jours'] for r in rows if debt(r)),default=0),
 'anciennete-ponderee':lambda:sum(r['jours']*debt(r) for r in rows)/d if d else None,
 'solde-net':lambda:f-p,'nombre-retards':lambda:sum(bool(debt(r) and r['jours']) for r in rows),
 'reste-par-facture':lambda:{r['id']:debt(r) for r in rows},
 'credit-par-facture':lambda:{r['id']:credit(r) for r in rows},
 'taux-factures-soldees':lambda:sum(not debt(r) for r in rows)/len(rows) if rows else None,
 'plus-gros-impaye':lambda:max(map(debt,rows),default=0),
 'paiements-partiels':lambda:[r['id'] for r in rows if 0<r['paye']<r['facture']],
 'factures-sans-paiement':lambda:[r['id'] for r in rows if r['paye']==0 and r['facture']>0]
 }[mode]()
if __name__=='__main__':
 with open(sys.argv[2],encoding='utf8') as f: print(json.dumps({'resultat':run(sys.argv[1],json.load(f))}))
