import json,sys
ENGINES={
 "recommande":lambda cible,stock: max(0,cible-stock),
 "retard":lambda reel,prevu: max(0,reel-prevu),
 "rendement":lambda utile,entree: 100*utile/entree,
 "charge":lambda durees: sum(durees),
 "anomalies":lambda mesures,cible,tolerance: [x for x in mesures if abs(x-cible)>tolerance],
 "allocation":lambda demande,stock: [min(demande,stock),max(0,demande-stock)],
 "budget":lambda budget,depenses: budget-sum(depenses),
 "tri":lambda interventions: sorted(interventions,key=lambda x:(-x[1],x[0])),
 "doublons":lambda references: sorted({x for x in references if references.count(x)>1}),
 "couverture":lambda requis,disponibles: sorted(set(requis)-set(disponibles)),
}
if __name__=="__main__": print(json.dumps(ENGINES[sys.argv[1]](**json.load(open(sys.argv[2],encoding="utf-8")))))
