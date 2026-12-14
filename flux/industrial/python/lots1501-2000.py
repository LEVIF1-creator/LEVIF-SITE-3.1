import math,json,sys
ENGINES={
 'lot-economique': (["demande","cout_commande","cout_stock"],lambda demande,cout_commande,cout_stock: math.sqrt(2*demande*cout_commande/cout_stock)),
 'stock-securite': (["delai_max","conso_max","delai_moyen","conso_moyenne"],lambda delai_max,conso_max,delai_moyen,conso_moyenne: max(0,delai_max*conso_max-delai_moyen*conso_moyenne)),
 'cout-non-qualite': (["rebuts","cout_rebut","reprises","cout_reprise"],lambda rebuts,cout_rebut,reprises,cout_reprise: rebuts*cout_rebut+reprises*cout_reprise),
 'capacite-goulot': (["cadence_a","cadence_b","cadence_c","heures"],lambda cadence_a,cadence_b,cadence_c,heures: min(cadence_a,cadence_b,cadence_c)*heures),
 'amortissement': (["achat","residuel","annees"],lambda achat,residuel,annees: (achat-residuel)/annees),
 'prix-marge': (["cout","marge_pct"],lambda cout,marge_pct: cout/(1-marge_pct/100)),
 'delai-pondere': (["quantite_a","jours_a","quantite_b","jours_b"],lambda quantite_a,jours_a,quantite_b,jours_b: (quantite_a*jours_a+quantite_b*jours_b)/(quantite_a+quantite_b)),
 'taux-service': (["livrees","demande"],lambda livrees,demande: 100*livrees/demande),
 'charge-restante': (["charge","heures_jour","postes"],lambda charge,heures_jour,postes: math.ceil(charge/(heures_jour*postes))),
 'ecart-prix-achat': (["quantite","prix_reel","prix_standard"],lambda quantite,prix_reel,prix_standard: quantite*(prix_reel-prix_standard)),
}
def run(mode,d):
 fields,fn=ENGINES[mode]
 if not isinstance(d,dict) or set(d)!=set(fields): raise ValueError('Champs invalides')
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Valeurs invalides')
 if any(d[k]>=100 for k in d if k.endswith('_pct')): raise ValueError('Pourcentage invalide')
 try: result=fn(**d)
 except ArithmeticError as e: raise ValueError('Calcul impossible') from e
 if not math.isfinite(result): raise ValueError('Resultat invalide')
 return result
if __name__=='__main__':
 with open(sys.argv[2],encoding='utf-8') as f: print(json.dumps(run(sys.argv[1],json.load(f))))
