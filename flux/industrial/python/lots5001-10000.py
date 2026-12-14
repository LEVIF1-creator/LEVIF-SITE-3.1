import json,sys,math
def run(mode,rows):
 if not isinstance(rows,list): raise ValueError('Liste requise')
 seen=set()
 for r in rows:
  if not isinstance(r,dict) or set(r)!= {'id','date','qty','cost'} or not isinstance(r['id'],str) or not r['id'] or r['id'] in seen: raise ValueError('Identifiant ou champs invalides')
  seen.add(r['id'])
  if any(type(r[k]) not in (int,float) or not math.isfinite(r[k]) or r[k]<0 for k in ('date','qty','cost')): raise ValueError('Nombre invalide')
 return {
  'fifo':lambda: sorted(rows,key=lambda r:r["date"]),
  'valorisation':lambda: sum(r["qty"]*r["cost"] for r in rows),
  'cout-unitaire':lambda: sum(r["qty"]*r["cost"] for r in rows)/sum(r["qty"] for r in rows) if sum(r["qty"] for r in rows) else None,
  'alertes-stock':lambda: [r["id"] for r in rows if r["qty"]<3],
  'budget':lambda: max(0,100-sum(r["qty"]*r["cost"] for r in rows)),
  'concentration':lambda: max((r["qty"] for r in rows),default=0)/sum(r["qty"] for r in rows) if sum(r["qty"] for r in rows) else None,
  'priorite-cout':lambda: [r["id"] for r in sorted(rows,key=lambda r:r["qty"]*r["cost"],reverse=True)],
  'echeances':lambda: [r["id"] for r in rows if r["date"]<=1],
  'inventaire':lambda: {r["id"]:r["qty"] for r in rows},
  'reapprovisionnement':lambda: {r["id"]:max(0,5-r["qty"]) for r in rows}
 }[mode]()
if __name__=='__main__':
 with open(sys.argv[2],encoding='utf8') as f: print(json.dumps(run(sys.argv[1],json.load(f))))
