import math,json,sys
FUNCTIONS={
 '21-aquaculture-ration-aliment': (["biomasse_kg","ration_pct"], lambda d: d['biomasse_kg']*d['ration_pct']/100),
 '21-aquaculture-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '22-apiculture-conditionnement-pots': (["miel_kg","pot_g"], lambda d: math.floor(d['miel_kg']*1000/d['pot_g'])),
 '22-apiculture-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '23-usinage-temps-cycle': (["pieces","minutes_piece","reglage_min"], lambda d: d['pieces']*d['minutes_piece']+d['reglage_min']),
 '23-usinage-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '24-fromagerie-rendement-lait': (["fromage_kg","lait_l"], lambda d: 100*d['fromage_kg']/d['lait_l']),
 '24-fromagerie-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '25-brasserie-volume-conditionne': (["bouteilles","cl"], lambda d: d['bouteilles']*d['cl']/100),
 '25-brasserie-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '26-serigraphie-encre-tirage': (["tirages","grammes_tirage"], lambda d: d['tirages']*d['grammes_tirage']/1000),
 '26-serigraphie-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '27-cordonnerie-surface-semelles': (["paires","cm2_semelle"], lambda d: 2*d['paires']*d['cm2_semelle']/10000),
 '27-cordonnerie-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '28-ebenisterie-cout-panneaux': (["panneaux","prix"], lambda d: d['panneaux']*d['prix']),
 '28-ebenisterie-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '29-lavage-auto-debit-journalier': (["heures","minutes_auto","postes"], lambda d: math.floor(d['heures']*60/d['minutes_auto'])*d['postes']),
 '29-lavage-auto-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
 '30-recyclage-taux-valorisation': (["masse_valorisee","masse_totale"], lambda d: 100*d['masse_valorisee']/d['masse_totale']),
 '30-recyclage-cout-lot': (["quantite","cout_unitaire","cout_fixe"], lambda d: d['quantite']*d['cout_unitaire']+d['cout_fixe']),
}
def process(key,d):
 fields,fn=FUNCTIONS[key]
 if not isinstance(d,dict) or set(d)!=set(fields): raise ValueError('Champs invalides')
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in d.values()): raise ValueError('Valeurs invalides')
 try: v=fn(d)
 except ArithmeticError as exc: raise ValueError('Calcul impossible') from exc
 if not math.isfinite(v): raise ValueError('Résultat invalide')
 return round(v,6)
if __name__=='__main__': print(json.dumps(process(sys.argv[1],json.loads(sys.argv[2]))))
