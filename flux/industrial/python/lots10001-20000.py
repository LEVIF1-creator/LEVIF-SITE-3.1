import json,sys,math
def run(mode,data):
 if not isinstance(data,dict) or set(data)!=set('abcd'): raise ValueError('Champs a,b,c,d requis')
 if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in data.values()): raise ValueError('Valeurs invalides')
 a,b,c,d=(data[k] for k in 'abcd')
 return {
  'reste-a-facturer':lambda: max(0,a-b),
  'taux-avancement':lambda: 100*b/a if a else None,
  'cout-previsionnel':lambda: a*c,
  'cout-engage':lambda: b*c,
  'ecart-budget':lambda: d-b*c,
  'besoin-financement':lambda: max(0,a*c-d),
  'productivite':lambda: b/c if c else None,
  'delai-restant':lambda: math.ceil(max(0,a-b)/c) if c else None,
  'taux-utilisation':lambda: 100*b/d if d else None,
  'surcapacite':lambda: max(0,d-a),
  'cout-restant':lambda: max(0,a-b)*c,
  'seuil-rentabilite':lambda: math.ceil(d/(a-c)) if a>c else None,
  'marge-unitaire':lambda: a-c,
  'recette-realisee':lambda: a*b,
  'resultat-operationnel':lambda: a*b-b*c-d,
  'taux-marge':lambda: 100*(a-c)/a if a else None,
  'rotation':lambda: a/b if b else None,
  'couverture-jours':lambda: b*c/a if a else None,
  'besoin-capacite':lambda: math.ceil(a/c) if c else None,
  'reserve-budget':lambda: max(0,d-a*c)
 }[mode]()
if __name__=='__main__':
 with open(sys.argv[2],encoding='utf8') as f: print(json.dumps({'resultat':run(sys.argv[1],json.load(f))}))
